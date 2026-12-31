
import os
import asyncio
import json
import time
from datetime import date
from threading import Lock

import httpx
from fastapi import FastAPI, HTTPException, Header, Response, Request
from pydantic import BaseModel, Field, field_validator, ValidationInfo

from observability import setup, request_id, get_logger
from messaging import publish_exam_scheduled


app = FastAPI(title="Exam Scheduler Service")

ROOM_SERVICE_URL = os.getenv(
    "ROOM_SERVICE_URL", "http://127.0.0.1:8100"
).rstrip("/")

REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "2"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))

scheduler_lock = Lock()
idempotency_records = {}
logger = get_logger("exam-scheduler")
LOSE_FIRST_REPLY = os.getenv("LOSE_FIRST_REPLY") == "1"
seen_request_ids = set()

@app.middleware("http")
async def lose_first_reply(request: Request, call_next):
    response = await call_next(request)
    rid = request.headers.get("X-Request-ID")
    if LOSE_FIRST_REPLY and request.method == "POST" and request.url.path == "/exams" and rid and rid not in seen_request_ids:
        seen_request_ids.add(rid)
        await asyncio.sleep(3)
    return response



class Exam(BaseModel):
    exam_id: str = Field(pattern=r"^EXAM-\d{4}$")
    course_code: str = Field(pattern=r"^[A-Z]{4}\d{4}$")
    day: date
    start_hour: int = Field(ge=8, le=19)
    end_hour: int = Field(ge=9, le=20)
    students: int = Field(ge=1, le=500)

    @field_validator("day")
    @classmethod
    def check_day_not_in_past(cls, value):
        if value < date.today():
            raise ValueError("Exam day cannot be in the past")
        return value


    @field_validator("end_hour")
    @classmethod
    def check_hours(cls, value, info: ValidationInfo):
        start_hour = info.data.get("start_hour")

        if start_hour is not None and start_hour >= value:
            raise ValueError("End hour must be after start hour")

        return value

class UpstreamHTTPError(Exception):
    pass


class UpstreamUnavailableError(Exception):
    pass


class UpstreamTimeoutError(Exception):
    pass


def request_with_retry(method: str, path: str, **kwargs):
    """Send a request with the same request ID on every retry."""

    url = f"{ROOM_SERVICE_URL}{path}"
    delays = [0.5, 1, 2]

    headers = kwargs.pop("headers", {})
    headers["X-Request-ID"] = request_id()
    kwargs["headers"] = headers

    for attempt in range(MAX_RETRIES + 1):
        logger.info(
            "Calling Room Booking Service",
            extra={
                "attempt": attempt + 1,
                "reason": "initial attempt" if attempt == 0 else "retry attempt",
            },
        )

        try:
            response = httpx.request(
                method,
                url,
                timeout=REQUEST_TIMEOUT,
                **kwargs,
            )

            if response.status_code >= 500:
                if attempt == MAX_RETRIES:
                    raise UpstreamHTTPError(
                        f"Room Booking Service returned HTTP {response.status_code}"
                    )

                wait_time = delays[min(attempt, len(delays) - 1)]

                logger.warning(
                    "Retrying after upstream server error",
                    extra={
                        "attempt": attempt + 1,
                        "reason": f"HTTP {response.status_code}",
                    },
                )

                time.sleep(wait_time)
                continue

            response.raise_for_status()
            return response

        
        except httpx.ConnectTimeout as error:
            if attempt == MAX_RETRIES:
                raise UpstreamUnavailableError(str(error)) from error

            wait_time = delays[min(attempt, len(delays) - 1)]

            logger.warning(
                "Retrying after connection timeout",
                extra={
                    "attempt": attempt + 1,
                    "reason": str(error) or "Connection timed out",
                },
            )

            time.sleep(wait_time)

        except httpx.TimeoutException as error:
            if attempt == MAX_RETRIES:
                raise UpstreamTimeoutError(str(error)) from error

            wait_time = delays[min(attempt, len(delays) - 1)]

            logger.warning(
                "Retrying after timeout",
                extra={
                    "attempt": attempt + 1,
                    "reason": str(error) or "Request timed out",
                },
            )

            time.sleep(wait_time)


        except httpx.ConnectError as error:
            if attempt == MAX_RETRIES:
                raise UpstreamUnavailableError(str(error)) from error

            wait_time = delays[min(attempt, len(delays) - 1)]

            logger.warning(
                "Retrying after connection error",
                extra={
                    "attempt": attempt + 1,
                    "reason": str(error),
                },
            )

            time.sleep(wait_time)

        except httpx.HTTPStatusError:
            raise

        except httpx.RequestError as error:
            raise UpstreamUnavailableError(str(error)) from error

    raise UpstreamUnavailableError("Request failed after all retries")


@app.get("/config")
def get_config():
    return {
        "room_service_url": ROOM_SERVICE_URL,
        "timeout": REQUEST_TIMEOUT,
        "max_retries": MAX_RETRIES,
    }


@app.post("/exams", status_code=201)
def schedule_exam(
    exam: Exam,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    with scheduler_lock:
        fingerprint = json.dumps(
            exam.model_dump(mode="json"),
            sort_keys=True
        )

        if idempotency_key:
            saved = idempotency_records.get(idempotency_key)

            if saved:
                if saved["fingerprint"] != fingerprint:
                    raise HTTPException(
                        status_code=422,
                        detail="Idempotency-Key was already used with a different request body",
                    )
                response.headers["Idempotency-Replayed"] = "true"
                return saved["response"]

        try:
            bookings_response = request_with_retry("GET", "/bookings")
            existing_bookings = bookings_response.json()

            for booking in existing_bookings:
                if booking["booking_id"] == exam.exam_id:
                    result = {
                        "exam_id": exam.exam_id,
                        "course_code": exam.course_code,
                        "room_id": booking["room_id"],
                        "status": "already booked",
                    }
                    response.headers["Idempotency-Replayed"] = "false"
                    if idempotency_key:
                        idempotency_records[idempotency_key] = {
                            "fingerprint": fingerprint,
                            "response": result,
                        }
                    return result

            rooms_response = request_with_retry("GET", "/rooms")
            rooms = rooms_response.json()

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
                    "purpose": exam.course_code,
                }

                try:
                    request_with_retry(
                        "PUT",
                        f"/bookings/{exam.exam_id}",
                        json=booking_data,
                    )
                except httpx.HTTPStatusError as error:
                    if error.response.status_code == 409:
                        continue
                    raise UpstreamHTTPError(
                        f"Room Booking Service returned HTTP "
                        f"{error.response.status_code}"
                    ) from error

                result = {
                    "exam_id": exam.exam_id,
                    "course_code": exam.course_code,
                    "room_id": room["id"],
                    "capacity": room["capacity"],
                    "status": "booked",
                }

                publish_exam_scheduled({
                    **exam.model_dump(mode="json"),
                    "room_id": room["id"],
                    "capacity": room["capacity"],
                })

                response.headers["Idempotency-Replayed"] = "false"
                if idempotency_key:
                    idempotency_records[idempotency_key] = {
                        "fingerprint": fingerprint,
                        "response": result,
                    }
                return result

            raise HTTPException(
                status_code=409,
                detail="No suitable free room is available",
            )

        except HTTPException:
            raise
        except UpstreamTimeoutError:
            raise HTTPException(
                status_code=504,
                detail="Room Booking Service request timed out",
            )
        except UpstreamUnavailableError:
            raise HTTPException(
                status_code=503,
                detail="Room Booking Service is unreachable",
            )
        except UpstreamHTTPError:
            raise HTTPException(
                status_code=502,
                detail="Room Booking Service returned an error after retries",
            )
@app.get("/health/live")
def health_live():
    return {"status": "alive"}


@app.get("/health/ready")
def health_ready():
    try:
        response = httpx.get(
            f"{ROOM_SERVICE_URL}/health/ready",
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        return {
            "status": "ready",
            "room_booking": "ready",
        }

    except (httpx.RequestError, httpx.HTTPStatusError):
        raise HTTPException(
            status_code=503,
            detail="Room Booking Service is not ready",
        )
setup(app, "exam-scheduler")







