\# Lab 4 – Making Exam Scheduler Observable



\## 1. Project Overview



This lab improves the Exam Scheduler and Room Booking services by adding input validation, structured JSON logging, request ID tracking, retry handling, and performance monitoring.



\## 2. Project Files



\- `exam\_scheduler.py` – Exam Scheduler FastAPI service.

\- `room\_booking\_service.py` – Room Booking FastAPI service.

\- `observability.py` – Shared logging, request ID, and error handling utilities.

\- `load\_test.py` – Sends 50 exam requests and measures response times.

\- `.gitignore` – Excludes virtual environments, cache files, and log files.



\## 3. How to Run the Services



Run the following commands from the repository root.



\### Room Booking Service (Port 8000)



```powershell

$env:ROOM\_SERVICE\_FAIL\_RATE="0.3"

$env:ROOM\_SERVICE\_DELAY="0"

$env:LOG\_FILE="C:\\Users\\TOP\\Documents\\bswe4123-labs\\lab4-assignment\\room\_booking.log"



.\\.venv\\Scripts\\python.exe -m uvicorn room\_booking\_service:app --app-dir .\\lab4-assignment --host 127.0.0.1 --port 8000 --no-access-log

```



\### Exam Scheduler (Port 8001)



```powershell

$env:ROOM\_SERVICE\_URL="http://127.0.0.1:8000"

$env:REQUEST\_TIMEOUT="2"

$env:MAX\_RETRIES="3"

$env:LOG\_FILE="C:\\Users\\TOP\\Documents\\bswe4123-labs\\lab4-assignment\\exam\_scheduler.log"



.\\.venv\\Scripts\\python.exe -m uvicorn exam\_scheduler:app --app-dir .\\lab4-assignment --host 127.0.0.1 --port 8001 --no-access-log

```



\## 4. Validation



Both services validate their input data.



\- Course codes and exam IDs must match their required patterns.

\- End hour must be after start hour.

\- Student count must be between 1 and 500.

\- Exam and booking dates cannot be in the past.

\- Multiple validation errors are returned together in one HTTP 422 response.



Validation tests confirmed that both services return all detected errors in a single response, including a request ID.



\## 5. HTTP Status Codes and Office Actions



| Status Code | Situation | Next Action for Exam Office |

|---|---|---|

| 201 | Exam booking created successfully | Confirm the booking and share room details. |

| 409 | No suitable room is available | Choose another time, date, or room. |

| 422 | Invalid input data | Correct the reported fields and resubmit. |

| 502 | Room Booking Service returned server errors after retries | Contact IT support and retry later. |

| 503 | Room Booking Service is unreachable | Check service availability and network connectivity, then retry. |

| 504 | Room Booking Service timed out | Check service performance and retry later. |



\## 6. Load Testing Results



The load test sent 50 exam requests while the Room Booking Service failure rate was configured to 0.3.



Results:



\- Total requests: 50

\- Successful requests (201): 49

\- Failed requests (502): 1

\- Requests that succeeded only after retry: 33

\- P50 response time: 733.04 ms

\- P95 response time: 4350.26 ms



The measurements represent the POST `/exams` endpoint.



\### Running the Load Test



With both services running, execute:



```powershell

.\\.venv\\Scripts\\python.exe .\\lab4-assignment\\load\_test.py

```



\## 7. Request ID and Retry Trace



Example request ID:



`3d787b52-88fe-4301-9dba-b4b273904e8f`



The request initially failed because the Room Booking Service returned HTTP 503.



The Exam Scheduler retried the request using the same request ID. The second attempt succeeded, and the exam booking was completed with HTTP 201.



The logs from both services showed the same request ID, allowing the complete request flow to be traced across services.



The request ID helped identify:

\- The original request.

\- The failed downstream attempt.

\- The retry attempt.

\- The successful booking operation.

\- The final response returned to the client.



\## 8. Structured Logging and Observability



Both services produce structured JSON logs containing information such as:



\- Timestamp

\- Service name

\- Log level

\- Request ID

\- HTTP method and path

\- Response status code

\- Request duration



The Exam Scheduler also logs retry attempts, attempt numbers, and failure reasons.



The same request ID is forwarded to the Room Booking Service on every retry, making distributed request tracing possible.



\## 9. Conclusion



This lab improved the observability and reliability of the Exam Scheduler system through input validation, structured JSON logging, request ID propagation, retry handling, meaningful HTTP status codes, and load testing.



