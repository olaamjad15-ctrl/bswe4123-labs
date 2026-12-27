\# Lab Assignment 6 – Exam Events for Everyone Who Needs Them



\## 1. Project Overview



This project extends the exam scheduling system using an event-driven architecture with RabbitMQ.



After an exam is successfully scheduled, the Exam Scheduler publishes a persistent `exam.scheduled` event.



Two independent consumers receive the event:



\- \*\*Notification Service:\*\* Creates an email-like notification in `outbox.txt`.

\- \*\*Timetable Service:\*\* Stores scheduled exams in `timetable.json`.



The scheduler does not wait for consumers to finish processing events.



\## 2. System Architecture



The system contains the following components:



1\. Room Booking Service

2\. Exam Scheduler

3\. RabbitMQ Message Broker

4\. Notification Consumer

5\. Timetable Consumer

6\. Exam Client



\### RabbitMQ Configuration



\- Host: `localhost`

\- AMQP Port: `5673`

\- Management UI: `http://localhost:15673`

\- Username: `guest`

\- Password: `guest`

\- Exchange: `exams.events`

\- Exchange Type: `topic`

\- Routing Key: `exam.scheduled`



\### Queues



| Queue | Purpose |

|---|---|

| `exam.notifications` | Notification events |

| `exam.timetable` | Timetable events |

| `exam.notifications.dlq` | Failed notification events |

| `exam.timetable.dlq` | Failed timetable events |



Each consumer has its own durable queue.



\## 3. Project Files



| File | Description |

|---|---|

| `exam\_scheduler.py` | Exam scheduling API and event publishing |

| `room\_booking\_service.py` | Room booking API |

| `messaging.py` | RabbitMQ connection and event publishing |

| `notifier.py` | Notification consumer |

| `timetable\_service.py` | Timetable consumer |

| `exams.py` | Command-line exam client |

| `observability.py` | Logging and request tracking |

| `exams.csv` | Dataset containing 30 exams |

| `exams-half.csv` | Dataset containing the first 15 exams |

| `requirements.txt` | Python dependencies |

| `.gitignore` | Excludes generated files |



\## 4. Requirements



\- Python 3.10 or later

\- Docker Desktop

\- RabbitMQ

\- Windows PowerShell 5.1 or later



\## 5. Installation



Open PowerShell in the repository root.



Create a virtual environment if one does not already exist:



```powershell

python -m venv .venv

```



Activate the virtual environment:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



Install the required dependencies:



```powershell

pip install -r .\\lab6-assignment\\requirements.txt

```



\## 6. Running the System



Each service and consumer should run in a separate PowerShell window.



\### Step 1: Start RabbitMQ



Make sure Docker Desktop is running.



Start the Lab 6 RabbitMQ container:



```powershell

docker start lab6-rabbitmq

```



Open the RabbitMQ Management UI:



`http://localhost:15673`



\### Step 2: Start the Room Booking Service



```powershell

.\\.venv\\Scripts\\python.exe -m uvicorn room\_booking\_service:app --app-dir .\\lab6-assignment --host 127.0.0.1 --port 8100

```



\### Step 3: Start the Exam Scheduler



```powershell

.\\.venv\\Scripts\\python.exe -m uvicorn exam\_scheduler:app --app-dir .\\lab6-assignment --host 127.0.0.1 --port 8101

```



\### Step 4: Start the Timetable Consumer



```powershell

.\\.venv\\Scripts\\python.exe .\\lab6-assignment\\timetable\_service.py

```



\### Step 5: Start Notification Worker 1



```powershell

$env:WORKER\_ID="notifier-1"

$env:NOTIFIER\_FAIL\_RATE="0.3"

.\\.venv\\Scripts\\python.exe .\\lab6-assignment\\notifier.py

```



\### Step 6: Start Notification Worker 2



Open another PowerShell window:



```powershell

$env:WORKER\_ID="notifier-2"

$env:NOTIFIER\_FAIL\_RATE="0.3"

.\\.venv\\Scripts\\python.exe .\\lab6-assignment\\notifier.py

```



Both notification workers share the same notification queue and processing database.



\### Step 7: Schedule Exams



Run the first batch of 15 exams:



```powershell

.\\.venv\\Scripts\\python.exe .\\lab6-assignment\\exams.py schedule-batch .\\lab6-assignment\\exams-half.csv

```



Stop Notification Worker 2 using `Ctrl+C` while the system is processing events.



Then submit the full dataset of 30 exams:



```powershell

.\\.venv\\Scripts\\python.exe .\\lab6-assignment\\exams.py schedule-batch .\\lab6-assignment\\exams.csv

```



\## 7. Reliability Features



\### Persistent Events



\- Events are published through a durable topic exchange.

\- Queues are declared as durable.

\- Messages use persistent delivery mode.

\- Publisher confirms are enabled.



\### Acknowledgment



Consumers use manual acknowledgment.



A message is acknowledged only after successful processing.



\### Retry Mechanism



Temporary processing failures are retried using delayed retry queues.



The retry delay increases exponentially:



\- First retry: 2 seconds

\- Second retry: 4 seconds

\- Third failure: Message is sent to the Dead Letter Queue.



\### Dead Letter Queue (DLQ)



Messages that fail three processing attempts are moved to the corresponding DLQ.



Malformed messages are sent to the DLQ immediately.



\### Duplicate Prevention



Consumers use SQLite databases to track processed `message\_id` values.



This prevents the same event from being processed more than once.



\## 8. Testing Results



The system was tested with 30 scheduled exams and a notification failure rate of 30%.



Notification Worker 2 was stopped during the test while Notification Worker 1 continued processing.



\### Batch 1: First 15 Exams



| Metric | Result |

|---|---:|

| Total exams | 15 |

| New bookings | 15 |

| Replayed bookings | 0 |

| Rejected bookings | 0 |

| Unknown results | 0 |

| P50 latency | 740.46 ms |

| P95 latency | 1753.62 ms |



\### Batch 2: Full Dataset of 30 Exams



| Metric | Result |

|---|---:|

| Total exams | 30 |

| New bookings | 14 |

| Replayed bookings | 16 |

| Rejected bookings | 0 |

| Unknown results | 0 |

| P50 latency | 100.08 ms |

| P95 latency | 1309.80 ms |



\### Final Verification



| Verification | Result |

|---|---:|

| Notification outbox entries | 30 |

| Unique notification entries | 30 |

| Missing notifications | 0 |

| Timetable entries | 30 |

| Unique timetable exams | 30 |

| Missing timetable exams | 0 |



\### Retry and DLQ Test



One notification event for `EXAM-0014` failed three processing attempts and was moved to `exam.notifications.dlq`.



The event was recovered by publishing it again to the notification queue while preserving the original DLQ message.



After recovery, the notification outbox contained all 30 exams exactly once.



Example log messages:



```text

WARNING:notifier:Temporary failure attempt=1 message\_id=... retry\_in=2s



ERROR:notifier:Sending event to DLQ after 3 attempts: ...

```



\## 9. Generated Runtime Files



The following files are generated while the system is running:



\- `outbox.txt`: Notification records.

\- `timetable.json`: Exams organized by day.

\- `notifier.db`: Notification deduplication records.

\- `timetable.db`: Timetable deduplication records.



These files are runtime data and are excluded from Git commits.



\## 10. Conclusion



The implementation demonstrates an event-driven exam scheduling system using RabbitMQ.



The system supports independent consumers, persistent messaging, manual acknowledgments, retries, dead-letter queues, and duplicate prevention.



The final test confirmed that all 30 scheduled exams appeared exactly once in both the notification outbox and the timetable.



