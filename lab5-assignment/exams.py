import argparse
import csv
import json
import logging
import time
import uuid
import hashlib
from pathlib import Path

import httpx


BASE_URL = "http://127.0.0.1:8001"
TIMEOUT = 2
MAX_RETRIES = 3

logger = logging.getLogger("exams-client")
logger.setLevel(logging.INFO)
handler = logging.FileHandler(
    Path(__file__).with_name("client.log"), encoding="utf-8"
)
handler.setFormatter(logging.Formatter("%(message)s"))
logger.addHandler(handler)


def log_request(request_id, method, path, status, duration):
    logger.info(json.dumps({
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "level": "INFO",
        "service": "exams-client",
        "request_id": request_id,
        "message": "Request completed",
        "method": method,
        "path": path,
        "status_code": status,
        "duration_ms": round(duration, 2),
    }))


def request(method, path, data=None, key=None):
    request_id = str(uuid.uuid4())
    headers = {"X-Request-ID": request_id}

    if key:
        headers["Idempotency-Key"] = key

    retry_allowed = method.upper() != "POST" or bool(key)
    operation_start = time.perf_counter()

    for attempt in range(1, MAX_RETRIES + 1):
        start = time.perf_counter()

        try:
            response = httpx.request(
                method,
                ("http://127.0.0.1:8000" if path.startswith(("/rooms", "/bookings"))
                 else BASE_URL) + path,
                json=data,
                headers=headers,
                timeout=TIMEOUT,
            )
            attempt_duration = (time.perf_counter() - start) * 1000
            log_request(request_id, method, path,
                        response.status_code, attempt_duration)

            if (response.status_code >= 500 and retry_allowed
                    and attempt < MAX_RETRIES):
                time.sleep(0.5 * attempt)
                continue

            total_duration = (time.perf_counter() - operation_start) * 1000
            return response, total_duration, attempt

        except httpx.RequestError:
            attempt_duration = (time.perf_counter() - start) * 1000
            log_request(request_id, method, path, "unknown", attempt_duration)

            if not retry_allowed or attempt == MAX_RETRIES:
                total_duration = (time.perf_counter() - operation_start) * 1000
                print(f"Request ID: {request_id} | UNKNOWN: no response received")
                return None, total_duration, attempt

            time.sleep(0.5 * attempt)

    total_duration = (time.perf_counter() - operation_start) * 1000
    return None, total_duration, MAX_RETRIES


def print_result(response):
    if response is None:
        return

    request_id = response.headers.get("X-Request-ID", "unknown")

    try:
        body = response.json()
    except ValueError:
        body = {}

    if response.status_code == 422:
        print(f"Request ID: {request_id} | REJECTED (422)")
        problems = body.get("error", {}).get("details", [])
        if not problems:
            print(body)
        for problem in problems:
            print(f"  {problem.get('field', 'input')}: "
                  f"{problem.get('message', 'Invalid value')}")
        return

    print(f"Request ID: {request_id} | HTTP {response.status_code} | {body}")


def command_rooms(args):
    response, _, _ = request("GET", "/rooms")
    print_result(response)


def command_schedule(args):
    data = {
        "exam_id": args.exam_id,
        "course_code": args.course_code,
        "day": args.day,
        "start_hour": args.start_hour,
        "end_hour": args.end_hour,
        "students": args.students,
    }

    key = args.key or str(uuid.uuid4())
    response, _, _ = request("POST", "/exams", data, key)
    print_result(response)


def command_show(args):
    response, _, _ = request("GET", f"/bookings/{args.exam_id}")
    print_result(response)


def command_batch(args):
    total = new = replayed = rejected = unknown = 0
    durations = []

    with open(args.csv_file, newline="", encoding="utf-8-sig") as file:
        exams = list(csv.DictReader(file))

    for exam in exams:
        total += 1
        exam_id = exam["exam_id"]

        data = {
            "exam_id": exam_id,
            "course_code": exam["course_code"],
            "day": exam["day"],
            "start_hour": int(exam["start_hour"]),
            "end_hour": int(exam["end_hour"]),
            "students": int(exam["students"]),
        }

        key = "exam-" + hashlib.sha256(
            exam_id.encode("utf-8")
        ).hexdigest()

        response, duration, attempts = request(
            "POST", "/exams", data, key
        )
        durations.append(duration)

        if response is None:
            unknown += 1
            print(f"{exam_id} | UNKNOWN")
        elif response.status_code == 422 or response.status_code == 409:
            rejected += 1
            print_result(response)
        elif response.status_code in (200, 201):
            if response.headers.get("Idempotency-Replayed", "").lower() == "true":
                replayed += 1
                print(f"{exam_id} | REPLAYED after retry")
            else:
                new += 1
                print(f"{exam_id} | SUCCESS")
        else:
            rejected += 1
            print_result(response)

    if durations:
        ordered = sorted(durations)
        p50 = ordered[int((len(ordered) - 1) * 0.50)]
        p95 = ordered[int((len(ordered) - 1) * 0.95)]
    else:
        p50 = p95 = 0

    print("\nBATCH SUMMARY")
    print(f"Total: {total}")
    print(f"New: {new}")
    print(f"Replayed after retry: {replayed}")
    print(f"Rejected: {rejected}")
    print(f"Unknown: {unknown}")
    print(f"Client P50: {p50:.2f} ms")
    print(f"Client P95: {p95:.2f} ms")


def main():
    parser = argparse.ArgumentParser(description="Exams Office Client")
    sub = parser.add_subparsers(dest="command", required=True)

    rooms = sub.add_parser("rooms")
    rooms.set_defaults(func=command_rooms)

    schedule = sub.add_parser("schedule")
    schedule.add_argument("--exam-id", required=True)
    schedule.add_argument("--course-code", required=True)
    schedule.add_argument("--day", required=True)
    schedule.add_argument("--start-hour", type=int, required=True)
    schedule.add_argument("--end-hour", type=int, required=True)
    schedule.add_argument("--students", type=int, required=True)
    schedule.add_argument("--key")
    schedule.set_defaults(func=command_schedule)

    show = sub.add_parser("show")
    show.add_argument("--exam-id", required=True)
    show.set_defaults(func=command_show)

    batch = sub.add_parser("schedule-batch")
    batch.add_argument("csv_file")
    batch.set_defaults(func=command_batch)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()



