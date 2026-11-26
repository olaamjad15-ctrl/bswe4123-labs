\# Lab Assignment 2: Campus Room Booking Service



\## Project Description



This project implements a Campus Room Booking Service using FastAPI and Pydantic.



The system allows users to:

\- Create and view campus rooms.

\- Retrieve room details.

\- Create and retrieve bookings.

\- Prevent overlapping bookings for the same room and date.

\- Delete existing bookings.



The service validates booking information, including room availability and allowed booking hours (8:00 AM to 8:00 PM).



\## Technologies Used



\- Python

\- FastAPI

\- Pydantic

\- HTTPX

\- Uvicorn



\## API Design



| HTTP Method | URI | Request Body | Success Status | Error Status |

|---|---|---|---|---|

| POST | `/rooms` | Room information (id, building, capacity) | 201 Created | 409 Conflict, 422 Validation Error |

| GET | `/rooms` | None | 200 OK | None |

| GET | `/rooms/{room\_id}` | None | 200 OK | 404 Not Found |

| PUT | `/bookings/{booking\_id}` | Booking information (room\_id, date, start\_hour, end\_hour, purpose) | 200 OK | 404 Not Found, 409 Conflict, 422 Validation Error |

| GET | `/bookings/{booking\_id}` | None | 200 OK | 404 Not Found |

| GET | `/bookings` | None | 200 OK | None |

| DELETE | `/bookings/{booking\_id}` | None | 204 No Content | 404 Not Found |



\### Validation Rules



\- Room capacity must be greater than zero.

\- Booking purpose cannot be empty.

\- Booking hours must be between 8:00 AM and 8:00 PM.

\- The end hour must be greater than the start hour.

\- A room cannot have overlapping bookings on the same date.

\- The room must exist before creating a booking.



\## Idempotency



The booking service uses the PUT method with a client-chosen booking ID.



Each booking has a unique ID provided by the client through the URL:



`PUT /bookings/{booking\_id}`



If the client sends the same request multiple times using the same booking ID and the same data, the service updates the existing booking instead of creating a duplicate.



The system was tested by sending the same booking request twice using the ID `BK101`.



Both requests returned status code `200 OK`, and an additional check confirmed that the booking exists only once.



\## Test Results



The application was tested using HTTPX.



The following test results were obtained:



| Test Case | Expected Status | Actual Status |

|---|---:|---:|

| Create Room | 201 | 201 |

| Duplicate Room | 409 | 409 |

| Create Booking | 200 | 200 |

| Booking Conflict | 409 | 409 |

| Idempotency - First Request | 200 | 200 |

| Idempotency - Second Request | 200 | 200 |

| Booking Room Not Found | 404 | 404 |

| Delete Booking | 204 | 204 |

| Booking Not Found | 404 | 404 |

| Invalid Booking | 422 | 422 |



All tests passed successfully.



The idempotency check also confirmed that the booking `BK101` exists only once after sending the same request twice.



\## How to Run the Project



1\. Activate the Python virtual environment.

2\. Install the required dependencies.

3\. Start the FastAPI server:



&#x20;  `uvicorn service:app --reload`



4\. Run the tests in another terminal:



&#x20;  `python test\_bookings.py`



5\. Open the API documentation:



&#x20;  `http://127.0.0.1:8000/docs`

