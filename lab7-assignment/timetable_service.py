import json
import os
import time
import random
import sqlite3
import logging
from pathlib import Path

import pika

logger = logging.getLogger("timetable")

HOST = os.getenv("RABBITMQ_HOST", "localhost")
PORT = int(os.getenv("RABBITMQ_PORT", "5673"))

QUEUE = "exam.timetable"
EXCHANGE = "exams.events"
DLX = "exams.dlx"
DLQ = "exam.timetable.dlq"

DB_PATH = Path(__file__).with_name("timetable.db")
JSON_PATH = Path(__file__).with_name("timetable.json")

FAIL_RATE = float(os.getenv("TIMETABLE_FAIL_RATE", "0"))


def save_exam(event):
    exam = event["exam"]

    with sqlite3.connect(DB_PATH, timeout=30) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS processed (
                message_id TEXT PRIMARY KEY,
                exam_data TEXT NOT NULL
            )
        """)

        db.execute("BEGIN IMMEDIATE")

        cursor = db.execute(
            "INSERT OR IGNORE INTO processed VALUES (?, ?)",
            (
                event["message_id"],
                json.dumps(exam),
            ),
        )

        if cursor.rowcount == 0:
            db.commit()
            return False

        rows = db.execute(
            "SELECT exam_data FROM processed ORDER BY rowid"
        ).fetchall()

        exams_by_day = {}

        for (exam_json,) in rows:
            item = json.loads(exam_json)
            day = item["day"]
            exams_by_day.setdefault(day, []).append(item)

        temporary = JSON_PATH.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(exams_by_day, indent=2),
            encoding="utf-8",
        )
        temporary.replace(JSON_PATH)

        db.commit()
        return True


def send_to_dlq(channel, method, body, reason):
    channel.basic_publish(
        exchange=DLX,
        routing_key=DLQ,
        body=body,
        properties=pika.BasicProperties(
            delivery_mode=2,
            content_type="application/json",
            headers={"failure_reason": reason},
        ),
    )
    channel.basic_ack(method.delivery_tag)


def run_consumer():
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host=HOST,
            port=PORT,
            credentials=pika.PlainCredentials(
                os.getenv("RABBITMQ_USER", "guest"),
                os.getenv("RABBITMQ_PASSWORD", "guest"),
            ),
            heartbeat=30,
        )
    )

    channel = connection.channel()

    channel.exchange_declare(EXCHANGE, "topic", durable=True)
    channel.exchange_declare(DLX, "direct", durable=True)

    channel.queue_declare(QUEUE, durable=True)
    channel.queue_bind(QUEUE, EXCHANGE, "exam.scheduled")

    channel.queue_declare(DLQ, durable=True)
    channel.queue_bind(DLQ, DLX, DLQ)

    channel.basic_qos(prefetch_count=1)
    channel.confirm_delivery()

    def callback(ch, method, properties, body):
        try:
            event = json.loads(body)

            if (
                not isinstance(event, dict)
                or not event.get("message_id")
                or event.get("event_type") != "exam.scheduled"
                or not isinstance(event.get("exam"), dict)
                or not event["exam"].get("exam_id")
                or not event["exam"].get("day")
            ):
                raise ValueError("Malformed exam event")

        except (ValueError, TypeError, KeyError) as error:
            logger.error("Malformed event sent to DLQ: %s", error)
            send_to_dlq(ch, method, body, "malformed")
            return

        with sqlite3.connect(DB_PATH, timeout=30) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS processed (
                    message_id TEXT PRIMARY KEY,
                    exam_data TEXT NOT NULL
                )
            """)

            already_done = db.execute(
                "SELECT 1 FROM processed WHERE message_id = ?",
                (event["message_id"],),
            ).fetchone()

        if already_done:
            ch.basic_ack(method.delivery_tag)
            logger.info("Duplicate skipped: %s", event["message_id"])
            return

        attempt = int((properties.headers or {}).get("attempt", 0)) + 1

        if random.random() < FAIL_RATE:
            if attempt >= 3:
                send_to_dlq(ch, method, body, "max_attempts")
                logger.error("Event moved to DLQ after 3 attempts")
            else:
                delay = 2 ** attempt
                logger.warning(
                    "Temporary failure attempt=%s message_id=%s retry_in=%ss",
                    attempt,
                    event["message_id"],
                    delay,
                )

                retry_queue = f"{QUEUE}.retry.{attempt}"

                ch.queue_declare(
                    queue=retry_queue,
                    durable=True,
                    arguments={
                        "x-message-ttl": delay * 1000,
                        "x-dead-letter-exchange": "",
                        "x-dead-letter-routing-key": QUEUE,
                    },
                )

                ch.basic_publish(
                    exchange="",
                    routing_key=retry_queue,
                    body=body,
                    properties=pika.BasicProperties(
                        delivery_mode=2,
                        content_type="application/json",
                        headers={"attempt": attempt},
                    ),
                )

                ch.basic_ack(method.delivery_tag)

            return

        saved = save_exam(event)
        ch.basic_ack(method.delivery_tag)

        logger.info(
            "Timetable updated exam=%s new=%s",
            event["exam"]["exam_id"],
            saved,
        )

    logger.info("Timetable consumer started")
    channel.basic_consume(queue=QUEUE, on_message_callback=callback)
    channel.start_consuming()

def main():
    retry_delay = 1

    while True:
        try:
            logger.info("Connecting to RabbitMQ...")
            run_consumer()

            logger.warning("Consumer stopped. Reconnecting...")

        except KeyboardInterrupt:
            logger.info("Timetable consumer stopped by user.")
            break

        except Exception:
            logger.exception("RabbitMQ connection failed.")

        logger.info("Retrying in %s seconds...", retry_delay)
        time.sleep(retry_delay)

        retry_delay = min(retry_delay * 2, 30)
        
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
