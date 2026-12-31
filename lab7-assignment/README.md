# Lab 7 – The Exam System in One Command

## 1. Project Overview

This project runs the Exam System using Docker Compose. It includes:

- **Room Booking Service:** Manages rooms and exam room reservations.
- **Exam Scheduler:** Receives exam requests, books rooms, and publishes exam events.
- **RabbitMQ:** Handles asynchronous communication between services.
- **Notifier:** Consumes exam notification events. It can run with multiple replicas.
- **Timetable Service:** Consumes exam scheduling events and handles timetable processing.

All application services use a shared Docker image: `exam-system:lab7`.

## 2. Project Files

| File | Purpose |
|---|---|
| `Dockerfile` | Builds the application image and configures the non-root user. |
| `compose.yaml` | Defines services, networking, health checks, dependencies, and ports. |
| `.dockerignore` | Excludes unnecessary files from the Docker build context. |
| `.gitignore` | Prevents environment secrets and temporary files from being committed. |
| `.env` | Stores local environment configuration. |
| `requirements.txt` | Lists Python dependencies. |
| `exam_scheduler.py` | Exam scheduling API. |
| `room_booking_service.py` | Room booking API. |
| `notifier.py` | Notification consumer with retry and reconnection logic. |
| `timetable_service.py` | Timetable event consumer. |
| `messaging.py` | RabbitMQ exchanges, queues, and message publishing configuration. |
| `observability.py` | Application observability and request logging support. |

## 3. Configuration

Environment variables are used for service URLs, RabbitMQ connection settings, retry limits, timeouts, and failure simulation.

The `.env` file is intentionally excluded from Git to protect credentials.

Before starting the project for the first time, create a local `.env` file using the provided `.env.example`:

```powershell
Copy-Item .env.example .env
```

Update the values if needed.

## 4. Run the Project

Start all services with:

```bash
docker compose up --build -d
```

Check the running containers:

```bash
docker compose ps
```

Stop the project:

```bash
docker compose down
```

## 5. Published Ports

Only the following ports are published on the host:

| Service | Host Port | Container Port |
|---|---:|---:|
| Exam Scheduler | 8101 | 8101 |
| RabbitMQ Management | 15673 | 15672 |

Room Booking, Notifier, and Timetable communicate through the internal Docker Compose network using service names. Their application ports are not published on the host.

## 6. Docker Image and Build Performance

The application image was built successfully.

| Measurement | Result |
|---|---:|
| First build time | 41.9 seconds |
| Rebuild after Python code change | 20.1 seconds |
| Image disk usage | 231 MB |
| Image content size | 55 MB |

During the rebuild, Docker reused the cached dependency installation layer. This means changing Python source files did not require reinstalling the Python dependencies.

The Dockerfile copies `requirements.txt` before the application source files to improve build caching.

The image also runs the application as a non-root user named `appuser`.

## 7. Health Checks and Service Recovery

The Room Booking Service and Exam Scheduler expose:

- `/health/live` – Checks whether the application is running.
- `/health/ready` – Checks whether the service is ready to handle requests.

Docker health checks are configured for Room Booking, Exam Scheduler, and RabbitMQ.

Exam Scheduler depends on Room Booking and RabbitMQ being healthy before starting.

### Successful health checks

The following endpoints were tested successfully:

- Exam Scheduler: `/health/live`
- Exam Scheduler: `/health/ready`
- Room Booking: `/health/live`
- Room Booking: `/health/ready`

The Exam Scheduler readiness response confirmed that Room Booking was ready.

### Failure and recovery test

Room Booking was stopped using:

```bash
docker compose stop room-booking
```

After stopping Room Booking:

- The Exam Scheduler readiness endpoint returned HTTP 503.
- The response indicated that Room Booking was not ready.
- Docker marked the Exam Scheduler container as `unhealthy` after repeated failed health checks. The observed failing streak was 6.

Room Booking was then restarted:

```bash
docker compose start room-booking
```

After recovery, both Room Booking and Exam Scheduler returned to a healthy state.

This test demonstrates that the Exam Scheduler readiness check detects the unavailability of its Room Booking dependency and recovers when the dependency becomes available again.

## 8. Scaling the Notifier Service

The Notifier service was scaled to three replicas:

```bash
docker compose up -d --scale notifier=3
```

The three containers started successfully:

- `notifier-1`
- `notifier-2`
- `notifier-3`

Each consumer connects to the same RabbitMQ notification queue: `exam.notifications`.

RabbitMQ distributes messages among consumers listening to the same queue.

### Test with 30 exams

Thirty exam requests were submitted to the Exam Scheduler API.

All 30 exams were successfully booked:

**Successful exams: 30 / 30**

The bookings were distributed among three rooms:

| Room | Number of Exams |
|---|---:|
| ROOM-101 | 10 |
| ROOM-102 | 10 |
| ROOM-103 | 10 |
| **Total** | **30** |

### Notification distribution

The Notifier logs confirmed that all 30 notification events were processed.

| Worker | Processed Notifications |
|---|---:|
| notifier-1 | 10 |
| notifier-2 | 10 |
| notifier-3 | 10 |
| **Total** | **30** |

The workers had different container identities, confirming that three separate consumer instances processed the messages.

This demonstrates successful message distribution across the three Notifier replicas.

## 9. Room Booking Replication Analysis

The Room Booking Service cannot safely run as three independent replicas with its current implementation.

The service stores rooms and bookings in Python dictionaries in application memory.

Each container would have its own separate copy of this data. Therefore:

- Replicas would not share room information.
- A booking created by one replica might not be visible to another.
- Two replicas could accept conflicting bookings because they do not share reservation state.

To support reliable horizontal scaling, the service should use a shared database such as PostgreSQL.

The database should enforce booking conflict rules through transactions and appropriate constraints or locking mechanisms. This would allow all replicas to access consistent reservation data and prevent conflicting bookings.

## 10. Conclusion

The Lab 7 implementation demonstrates:

- Docker image building and dependency layer caching.
- Non-root application execution.
- Docker Compose service orchestration and internal networking.
- Environment-based configuration.
- Health checks and dependency-aware startup.
- Detection and recovery from service unavailability.
- Scaling the Notifier service to three replicas.
- Successful processing of 30 exam notification events across all three workers.

The Room Booking Service requires shared persistent storage before it can be safely scaled horizontally.