
import os
import time
from datetime import date
from threading import Lock

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator


app = FastAPI(title="Exam Scheduler Service")

ROOM_SERVICE_URL = os.getenv(
    "ROOM_SERVICE_URL", "http://127.0.0.1:8000"
).rstrip("/")

REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "2"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))

# Prevent simultaneous requests for the same exam in this process.
scheduler_lock = Lock()


class Exam(BaseModel):
    exam_id: str
    course_code: str
    day: date
    start_hour: int = Field(ge=8, le=19)
    end_hour: int = Field(ge=9, le=20)
    students: int = Field(gt=0)

    @model_validator(mode="after")
    def check_hours(self):
        if self.start_hour >= self.end_hour:
            raise ValueError("End hour must be after start hour")
        return self



def request_with_retry(method: str, path: str, **kwargs):
    """Retry timeouts, connection errors, and server errors."""
    url = f"{ROOM_SERVICE_URL}{path}"
    delays = [0.5, 1, 2]

    for attempt in range(MAX_RETRIES + 1):
        try:
            print(f"Request attempt {attempt + 1}/{MAX_RETRIES + 1}: {method} {path}")

            response = httpx.request(
                method,
                url,
                timeout=REQUEST_TIMEOUT,
                **kwargs
            )

            if response.status_code >= 500:
                if attempt == MAX_RETRIES:
                    response.raise_for_status()

                wait_time = delays[min(attempt, len(delays) - 1)]
                print(f"Server error {response.status_code}. Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
                continue

            response.raise_for_status()
            return response

        except (httpx.TimeoutException, httpx.ConnectError) as error:
            if attempt == MAX_RETRIES:
                print("Maximum retries reached.")
                raise

            wait_time = delays[min(attempt, len(delays) - 1)]
            print(f"Connection/timeout error: {error}")
            print(f"Retrying in {wait_time} seconds...")
            time.sleep(wait_time)

    raise RuntimeError("Request failed after all retries")



@app.get("/config")
def get_config():
    return {
        "room_service_url": ROOM_SERVICE_URL,
        "timeout": REQUEST_TIMEOUT,
        "max_retries": MAX_RETRIES
    }


@app.post("/exams", status_code=201)
def schedule_exam(exam: Exam):
    with scheduler_lock:
        try:
            # Check whether this exam was already booked.
            bookings_response = request_with_retry("GET", "/bookings")
            existing_bookings = bookings_response.json()

            for booking in existing_bookings:
                if booking["booking_id"] == exam.exam_id:
                    return {
                        "exam_id": exam.exam_id,
                        "course_code": exam.course_code,
                        "room_id": booking["room_id"],
                        "status": "already booked"
                    }

            rooms_response = request_with_retry("GET", "/rooms")
            rooms = rooms_response.json()

            # Find rooms that are large enough and not already booked.
            suitable_rooms = [
                room for room in rooms
                if room["capacity"] >= exam.students
            ]
            suitable_rooms.sort(key=lambda room: room["capacity"])

            for room in suitable_rooms:
                room_is_free = True

                for booking in existing_bookings:
                    same_room = booking["room_id"] == room["id"]
                    same_day = booking["date"] == exam.day.isoformat()
                    overlaps = (
                        exam.start_hour < booking["end_hour"]
                        and exam.end_hour > booking["start_hour"]
                    )

                    if same_room and same_day and overlaps:
                        room_is_free = False
                        break

                if not room_is_free:
                    continue

                booking_data = {
                    "room_id": room["id"],
                    "date": exam.day.isoformat(),
                    "start_hour": exam.start_hour,
                    "end_hour": exam.end_hour,
                    "purpose": exam.course_code
                }

                try:
                    request_with_retry(
                        "PUT",
                        f"/bookings/{exam.exam_id}",
                        json=booking_data
                    )
                except httpx.HTTPStatusError as error:
                    if error.response.status_code == 409:
                        # This room became unavailable; try the next one.
                        continue
                    raise

                return {
                    "exam_id": exam.exam_id,
                    "course_code": exam.course_code,
                    "room_id": room["id"],
                    "capacity": room["capacity"],
                    "status": "booked"
                }

            raise HTTPException(
                status_code=409,
                detail="No suitable free room is available"
            )

        except HTTPException:
            raise
        except (httpx.RequestError, httpx.HTTPStatusError, RuntimeError):
            raise HTTPException(
                status_code=503,
                detail="Room Booking Service is unavailable"
            )
