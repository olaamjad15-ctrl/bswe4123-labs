
import os
import asyncio
import random
from datetime import date

from pydantic import (
    BaseModel,
    Field,
    ValidationInfo,
    field_validator,
)
from fastapi import FastAPI, HTTPException, Path
from fastapi.responses import JSONResponse

from observability import setup, error_body


app = FastAPI(title="Room Booking Service")


class Room(BaseModel):
    id: str
    building: str
    capacity: int = Field(gt=0)


class Booking(BaseModel):
    room_id: str
    date: date
    start_hour: int = Field(ge=8, le=19)
    end_hour: int = Field(ge=9, le=20)
    purpose: str = Field(pattern=r"^[A-Z]{4}\d{4}$")

    @field_validator("date")
    @classmethod
    def check_date_not_in_past(cls, value):
        if value < date.today():
            raise ValueError("Booking date cannot be in the past")
        return value

    @field_validator("end_hour")
    @classmethod
    def check_booking_hours(cls, value, info: ValidationInfo):
        start_hour = info.data.get("start_hour")

        if start_hour is not None and start_hour >= value:
            raise ValueError("End hour must be after start hour")

        return value


rooms: dict[str, Room] = {}
bookings: dict[str, Booking] = {}


@app.get("/health/live")
def health_live():
    return {"status": "alive"}


@app.get("/health/ready")
def health_ready():
    return {"status": "ready"}


@app.middleware("http")
async def simulate_delay_and_failures(request, call_next):

    # Health checks must not be affected by simulated failures
    if request.url.path in ["/health/live", "/health/ready"]:
        return await call_next(request)

    delay = float(os.getenv("ROOM_SERVICE_DELAY", "0"))

    if delay > 0:
        await asyncio.sleep(delay)

    fail_rate = float(os.getenv("ROOM_SERVICE_FAIL_RATE", "0.3"))
    fail_rate = max(0.0, min(1.0, fail_rate))

    if random.random() < fail_rate:
        return JSONResponse(
            status_code=503,
            content=error_body(
                503,
                "Simulated Room Booking Service failure",
            ),
        )

    return await call_next(request)


@app.post("/rooms", status_code=201)
def create_room(room: Room):
    if room.id in rooms:
        raise HTTPException(
            status_code=409,
            detail="Room already exists",
        )

    rooms[room.id] = room
    return room


@app.get("/rooms")
def get_rooms():
    return list(rooms.values())


@app.get("/rooms/{room_id}")
def get_room(room_id: str):
    if room_id not in rooms:
        raise HTTPException(
            status_code=404,
            detail="Room not found",
        )

    return rooms[room_id]


@app.put("/bookings/{booking_id}")
def create_booking(
    booking_id: str = Path(pattern=r"^EXAM-\d{4}$"),
    booking: Booking = None,
):
    if booking.room_id not in rooms:
        raise HTTPException(
            status_code=404,
            detail="Room not found",
        )

    for existing_id, existing_booking in bookings.items():
        if existing_id == booking_id:
            continue

        if (
            existing_booking.room_id == booking.room_id
            and existing_booking.date == booking.date
            and booking.start_hour < existing_booking.end_hour
            and booking.end_hour > existing_booking.start_hour
        ):
            raise HTTPException(
                status_code=409,
                detail="Booking time conflict",
            )

    bookings[booking_id] = booking

    return {
        "booking_id": booking_id,
        **booking.model_dump(),
    }


@app.get("/bookings/{booking_id}")
def get_booking(booking_id: str):
    if booking_id not in bookings:
        raise HTTPException(
            status_code=404,
            detail="Booking not found",
        )

    return {
        "booking_id": booking_id,
        **bookings[booking_id].model_dump(),
    }


@app.delete("/bookings/{booking_id}", status_code=204)
def delete_booking(booking_id: str):
    if booking_id not in bookings:
        raise HTTPException(
            status_code=404,
            detail="Booking not found",
        )

    del bookings[booking_id]
    return


@app.get("/bookings")
def get_bookings():
    return [
        {
            "booking_id": booking_id,
            **booking.model_dump(),
        }
        for booking_id, booking in bookings.items()
    ]


setup(app, "room-booking-service")
