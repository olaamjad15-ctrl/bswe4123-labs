import httpx

BASE_URL = "http://127.0.0.1:8000"


def print_result(test_name, response):
    print(f"{test_name}: {response.status_code}")

def test_create_room():
    response = httpx.post(
        f"{BASE_URL}/rooms",
        json={
            "id": "R101",
            "building": "Science",
            "capacity": 25
        }
    )

    print_result("Create Room", response)
    assert response.status_code == 201

def test_duplicate_room():
    response = httpx.post(
        f"{BASE_URL}/rooms",
        json={
            "id": "R101",
            "building": "Science",
            "capacity": 25
        }
    )

    print_result("Duplicate Room", response)
    assert response.status_code == 409

def test_create_booking():
    response = httpx.put(
        f"{BASE_URL}/bookings/BK101",
        json={
            "room_id": "R101",
            "date": "2026-11-27",
            "start_hour": 10,
            "end_hour": 12,
            "purpose": "Study Group"
        }
    )

    print_result("Create Booking", response)
    assert response.status_code == 200


def test_booking_conflict():
    response = httpx.put(
        f"{BASE_URL}/bookings/BK102",
        json={
            "room_id": "R101",
            "date": "2026-11-27",
            "start_hour": 11,
            "end_hour": 13,
            "purpose": "Group Meeting"
        }
    )

    print_result("Booking Conflict", response)
    assert response.status_code == 409


def test_idempotency():
    booking_data = {
        "room_id": "R101",
        "date": "2026-11-27",
        "start_hour": 10,
        "end_hour": 12,
        "purpose": "Study Group"
    }

    first_response = httpx.put(
        f"{BASE_URL}/bookings/BK101",
        json=booking_data
    )

    second_response = httpx.put(
        f"{BASE_URL}/bookings/BK101",
        json=booking_data
    )

    print_result("Idempotency - First Request", first_response)
    print_result("Idempotency - Second Request", second_response)
    all_bookings = httpx.get(f"{BASE_URL}/bookings").json()

    booking_count = sum(
        1 for booking in all_bookings
        if booking["booking_id"] == "BK101"
    )

    assert booking_count == 1
    print("Idempotency Check: Booking exists only once")


    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert first_response.json() == second_response.json()

def test_delete_booking():
    response = httpx.delete(
        f"{BASE_URL}/bookings/BK101"
    )

    print_result("Delete Booking", response)
    assert response.status_code == 204

def test_booking_not_found():
    response = httpx.get(
        f"{BASE_URL}/bookings/BK101"
    )

    print_result("Booking Not Found", response)
    assert response.status_code == 404

def test_invalid_booking():
    response = httpx.put(
        f"{BASE_URL}/bookings/BK103",
        json={
            "room_id": "R101",
            "date": "2026-11-27",
            "start_hour": 7,
            "end_hour": 12,
            "purpose": "Invalid Booking"
        }
    )

    print_result("Invalid Booking", response)
    assert response.status_code == 422

def test_booking_room_not_found():
    response = httpx.put(
        f"{BASE_URL}/bookings/BK104",
        json={
            "room_id": "NO_ROOM",
            "date": "2026-11-27",
            "start_hour": 10,
            "end_hour": 12,
            "purpose": "Test"
        }
    )
    print_result("Booking Room Not Found", response)
    assert response.status_code == 404

if __name__ == "__main__":
    test_create_room()
    test_duplicate_room()
    test_create_booking()
    test_booking_conflict()
    test_idempotency()
    test_booking_room_not_found()
    test_delete_booking()
    test_booking_not_found()
    test_invalid_booking()


