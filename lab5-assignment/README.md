# Lab 5 - Exams Office Client

## Overview
An Exams Office CLI client integrated with:
- Exam Scheduler (port 8001)
- Room Booking Service (port 8000)

The client supports room listing, exam scheduling, booking lookup, and CSV batch scheduling.

## Project Files
- exams.py: CLI client.
- exam_scheduler.py: Exam Scheduler API with idempotency.
- room_booking_service.py: Room Booking Service API.
- observability.py: JSON structured logging.
- exams.csv: 30 exams.
- exams-half.csv: 15 exams for partial-run testing.
- .gitignore: Excludes logs and Python cache files.

## Requirements
Python 3.10 or later.

Install dependencies:
    pip install fastapi uvicorn httpx pydantic

## Running the Services

Open separate PowerShell windows from the repository root.

### Window 1 - Room Booking Service
    $env:ROOM_SERVICE_FAIL_RATE="0"
    $env:ROOM_SERVICE_DELAY="0"
    $env:LOG_FILE="$PWD\lab5-assignment\room_booking.log"
    .\.venv\Scripts\python.exe -m uvicorn room_booking_service:app --app-dir .\lab5-assignment --host 127.0.0.1 --port 8000 --no-access-log

### Window 2 - Exam Scheduler
For normal operation:
    $env:ROOM_SERVICE_URL="http://127.0.0.1:8000"
    $env:REQUEST_TIMEOUT="2"
    $env:MAX_RETRIES="3"
    $env:LOG_FILE="$PWD\lab5-assignment\exam_scheduler.log"
    .\.venv\Scripts\python.exe -m uvicorn exam_scheduler:app --app-dir .\lab5-assignment --host 127.0.0.1 --port 8001 --no-access-log

For lost first reply simulation, set this before starting Exam Scheduler:
    $env:LOSE_FIRST_REPLY="1"

### Window 3 - CLI Client

List rooms:
    .\.venv\Scripts\python.exe .\lab5-assignment\exams.py rooms

Schedule an exam:
    .\.venv\Scripts\python.exe .\lab5-assignment\exams.py schedule --exam-id EXAM-0034 --course-code COMP1001 --day 2027-01-18 --start-hour 9 --end-hour 11 --students 35 --key test-exam-0034

Show an exam:
    .\.venv\Scripts\python.exe .\lab5-assignment\exams.py show --exam-id EXAM-0034

Run batch scheduling:
    .\.venv\Scripts\python.exe .\lab5-assignment\exams.py schedule-batch .\lab5-assignment\exams.csv

## Idempotency
- Same key and same request body: returns the stored result without creating another booking.
- Same key and different request body: returns HTTP 422.
- The batch client derives a stable key from each exam ID.
- POST requests are retried only when an idempotency key is supplied.
- Idempotency records are stored in memory and cleared when Exam Scheduler restarts.

## Testing Results

A partial batch of 15 exams was run using exams-half.csv.

The full CSV contains 30 exams and was rerun to verify idempotent behavior.

Lost reply simulation:
- Total exams: 30
- New bookings: 0
- Replayed after retry: 30
- Rejected: 0
- Unknown: 0

Duplicate booking verification:
- Total bookings: 34
- Unique exam IDs: 34
- Duplicate exam IDs: 0

## Performance Measurements

Measurements from the final lost-reply batch run:

| Component | P50 | P95 |
|---|---:|---:|
| Client | 2561.66 ms | 2590.95 ms |
| Exam Scheduler | 96.81 ms | 3048.09 ms |
| Room Booking Service | 1.09 ms | 1.85 ms |

Client measurements include retry waiting time. The delayed first replies increase client and Exam Scheduler latency. Room Booking Service operations completed quickly.

## Logging
The application creates:
- client.log
- exam_scheduler.log
- room_booking.log

Log files are excluded from Git using .gitignore and should not be committed.

## Notes
- Start Room Booking Service before Exam Scheduler.
- Keep both services running while using the CLI.
- Restarting Exam Scheduler clears its in-memory idempotency records.
