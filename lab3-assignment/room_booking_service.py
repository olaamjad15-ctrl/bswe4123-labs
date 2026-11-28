
import os
import asyncio
from datetime import date

from pydantic import BaseModel, Field, model_validator
from fastapi import HTTPException, FastAPI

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
    purpose: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_booking_hours(self):
        if self.start_hour >= self.end_hour:
            raise ValueError("End hour must be after start hour")
        return self


rooms: dict[str, Room] = {}
bookings: dict[str, Booking] = {}


# Add a configurable delay to every incoming request.
@app.middleware("http")
async def add_request_delay(request, call_next):
    delay = float(os.getenv("ROOM_SERVICE_DELAY", "0"))
    if delay > 0:
        await asyncio.sleep(delay)

    response = await call_next(request)
    return response


@app.post("/rooms", status_code=201)
def create_room(room: Room):
    if room.id in rooms:
        raise HTTPException(
            status_code=409,
            detail="Room already exists"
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
            detail="Room not found"
        )

    return rooms[room_id]


@app.put("/bookings/{booking_id}")
def create_booking(booking_id: str, booking: Booking):

    if booking.room_id not in rooms:
        raise HTTPException(
            status_code=404,
            detail="Room not found"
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
                detail="Booking time conflict"
            )

    bookings[booking_id] = booking

    return {
        "booking_id": booking_id,
        **booking.model_dump()
    }


@app.get("/bookings/{booking_id}")
def get_booking(booking_id: str):
    if booking_id not in bookings:
        raise HTTPException(
            status_code=404,
            detail="Booking not found"
        )

    return {
        "booking_id": booking_id,
        **bookings[booking_id].model_dump()
    }


@app.delete("/bookings/{booking_id}", status_code=204)
def delete_booking(booking_id: str):
    if booking_id not in bookings:
        raise HTTPException(
            status_code=404,
            detail="Booking not found"
        )

    del bookings[booking_id]
    return


@app.get("/bookings")
def get_bookings():
    return [
        {
            "booking_id": booking_id,
            **booking.model_dump()
        }
        for booking_id, booking in bookings.items()
    ]
