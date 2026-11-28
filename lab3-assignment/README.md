\# BSWE4123 - Lab Assignment 3: Exam Scheduler Service



\## 1. Project Overview



This project implements an Exam Scheduler Service using FastAPI. It communicates with a separate Room Booking Service to find and reserve suitable rooms for exams.



The project contains two independent services:



\- \*\*Room Booking Service:\*\* Manages rooms and bookings.

\- \*\*Exam Scheduler Service:\*\* Receives exam requests, finds available rooms, and books them.



\## 2. Requirements



\- Python 3.10+

\- FastAPI

\- Uvicorn

\- HTTPX



Install dependencies:



```powershell

pip install fastapi uvicorn httpx

```



\## 3. How to Run the Services



\### Terminal 1: Room Booking Service



```powershell

cd lab3-assignment

$env:ROOM\_SERVICE\_DELAY="0"

python -m uvicorn room\_booking\_service:app --host 127.0.0.1 --port 8000

```



\### Terminal 2: Exam Scheduler Service



```powershell

cd lab3-assignment

$env:ROOM\_SERVICE\_URL="http://127.0.0.1:8000"

$env:REQUEST\_TIMEOUT="2"

$env:MAX\_RETRIES="3"

python -m uvicorn exam\_scheduler:app --host 127.0.0.1 --port 8001

```



\## 4. Configuration



The Exam Scheduler Service supports the following environment variables:



| Variable | Description | Default |

|---|---|---|

| ROOM\_SERVICE\_URL | Room Booking Service URL | http://127.0.0.1:8000 |

| REQUEST\_TIMEOUT | HTTP request timeout in seconds | 2 |

| MAX\_RETRIES | Maximum number of retries | 3 |



Configuration can be checked using:



```http

GET http://127.0.0.1:8001/config

```



\## 5. API Endpoints



\### Room Booking Service (Port 8000)



\- `POST /rooms` - Add a room.

\- `GET /rooms` - List all rooms.

\- `GET /rooms/{room\_id}` - Get room details.

\- `PUT /bookings/{booking\_id}` - Create or update a booking.

\- `GET /bookings` - List bookings.

\- `DELETE /bookings/{booking\_id}` - Delete a booking.



\### Exam Scheduler Service (Port 8001)



\- `POST /exams` - Schedule an exam.

\- `GET /config` - Display service configuration.



\### Example Exam Request



```json

{

&#x20; "exam\_id": "EXAM-CS101-2026",

&#x20; "course\_code": "CS101",

&#x20; "day": "2026-12-10",

&#x20; "start\_hour": 9,

&#x20; "end\_hour": 11,

&#x20; "students": 40

}

```



\### Expected Responses



\- \*\*201 Created:\*\* Exam successfully booked.

\- \*\*409 Conflict:\*\* No suitable free room is available.

\- \*\*503 Service Unavailable:\*\* Room Booking Service is unavailable after retries.



\## 6. Retry Mechanism



The Exam Scheduler Service retries requests when it encounters:



\- Connection errors.

\- Request timeouts.

\- Server errors (HTTP 5xx).



The retry delays use exponential backoff:



| Retry | Waiting Time |

|---|---|

| 1 | 0.5 seconds |

| 2 | 1 second |

| 3 | 2 seconds |



HTTP 404 and 409 errors are not retried because they represent client or resource conflicts rather than temporary service failures.



\### Retry Demonstration



The Room Booking Service was stopped while an exam scheduling request was running. The scheduler attempted to contact it multiple times.



Observed retry log:



```text

Request attempt 1/4: GET /bookings

Connection/timeout error

Retrying in 0.5 seconds...



Request attempt 2/4: GET /bookings

Connection/timeout error

Retrying in 1 seconds...



Request attempt 3/4: GET /bookings

Connection/timeout error

Retrying in 2 seconds...



Request attempt 4/4: GET /bookings

Maximum retries reached.



503 Service Unavailable

```



The service was restarted, but it did not become available within the retry window. Therefore, the scheduler returned HTTP 503 after exhausting its retries.



\### Idempotency



The scheduler uses the exam ID as the booking ID and checks existing bookings before creating a reservation. It uses the PUT method with the same booking ID, so repeating the same booking request does not create a new booking with a different ID.



This helps prevent duplicate bookings when requests are retried. The services currently use in-memory storage, so data is lost when the Room Booking Service restarts.



\## 7. Delay and Timeout Experiments



Three experiments were conducted using different Room Booking Service delays and request timeout values.



| Test | Service Delay | Request Timeout | HTTP Status | Response Time |

|---|---:|---:|---:|---:|

| 1 | 3 seconds | 2 seconds | 503 | 11.80 seconds |

| 2 | 1 second | 2 seconds | 201 | 3.18 seconds |

| 3 | 0.5 seconds | 1 second | 201 | 1.67 seconds |



\### Analysis



\*\*Test 1:\*\* The service delay (3 seconds) was longer than the request timeout (2 seconds). Requests timed out repeatedly, and the scheduler returned HTTP 503 after exhausting its retries.



\*\*Test 2:\*\* The service delay (1 second) was within the timeout (2 seconds). The scheduler successfully booked the exam and returned HTTP 201.



\*\*Test 3:\*\* The service delay (0.5 seconds) was shorter than the timeout (1 second). The request completed successfully with HTTP 201 and a shorter overall response time.



\### Conclusion



The experiments demonstrate that timeout and retry settings affect the reliability and response time of distributed services. A suitable timeout should allow normal requests to complete while retries help recover from temporary failures.



\## 8. Notes



\- Both services run independently on different ports.

\- The Room Booking Service uses the `ROOM\_SERVICE\_DELAY` environment variable to simulate network or processing delays.

\- Room and booking data are stored in memory and are not persistent across service restarts.

\- The scheduler uses retry logic with exponential backoff to handle temporary service failures.

