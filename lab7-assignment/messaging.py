
import json
import os
import uuid
import pika
import logging

logger = logging.getLogger("exam-messaging")

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5673"))

EXCHANGE_NAME = "exams.events"
ROUTING_KEY = "exam.scheduled"
DLX_NAME = "exams.dlx"


def publish_exam_scheduled(exam_data):
    message_id = str(uuid.uuid4())

    event = {
        "message_id": message_id,
        "event_type": "exam.scheduled",
        "exam": exam_data,
    }

    try:
        connection = pika.BlockingConnection(
            pika.ConnectionParameters(
                host=RABBITMQ_HOST,
                port=RABBITMQ_PORT,
                credentials=pika.PlainCredentials(
                    os.getenv("RABBITMQ_USER", "guest"),
                    os.getenv("RABBITMQ_PASSWORD", "guest"),
                ),
                connection_attempts=1,
                socket_timeout=3,
                blocked_connection_timeout=3,
            )
        )

        channel = connection.channel()

        channel.exchange_declare(
            exchange=EXCHANGE_NAME,
            exchange_type="topic",
            durable=True,
        )

        channel.exchange_declare(
            exchange=DLX_NAME,
            exchange_type="direct",
            durable=True,
        )

        queues = [
            ("exam.notifications", "exam.notifications.dlq"),
            ("exam.timetable", "exam.timetable.dlq"),
        ]

        for queue_name, dlq_name in queues:
            channel.queue_declare(queue=queue_name, durable=True)
            channel.queue_bind(
                exchange=EXCHANGE_NAME,
                queue=queue_name,
                routing_key=ROUTING_KEY,
            )

            channel.queue_declare(queue=dlq_name, durable=True)
            channel.queue_bind(
                exchange=DLX_NAME,
                queue=dlq_name,
                routing_key=dlq_name,
            )

        channel.confirm_delivery()

        channel.basic_publish(
            exchange=EXCHANGE_NAME,
            routing_key=ROUTING_KEY,
            body=json.dumps(event),
            properties=pika.BasicProperties(
                delivery_mode=2,
                content_type="application/json",
                message_id=message_id,
            ),
            mandatory=True,
        )

        connection.close()

        logger.info(
            "Exam event published",
            extra={
                "message_id": message_id,
                "exam_id": exam_data["exam_id"],
            },
        )
        return True

    except Exception:
        logger.exception(
            "Failed to publish exam event",
            extra={
                "message_id": message_id,
                "exam_id": exam_data["exam_id"],
            },
        )
        return False
