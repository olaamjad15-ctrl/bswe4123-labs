# Lab Assignment 1: Is the Service Up, Slow or Down?

**Course:** BSWE 4123 – Distributed Software Systems

## 1. Introduction

The goal of this assignment is to build a health monitoring system that checks multiple services and classifies them as UP, SLOW, or DOWN based on their response times and availability.

Three FastAPI service instances were executed locally on different ports:

- Service 1: `http://127.0.0.1:8001`
- Service 2: `http://127.0.0.1:8002`
- Service 3: `http://127.0.0.1:8003`

All three instances ran on the same computer using separate processes and ports.

## 2. Service Implementation

The original `service.py` was updated with a `/health` endpoint.

The endpoint returns:
- Service status: `ok`
- Uptime in seconds.

An environment variable named `HEALTH_DELAY` was added to simulate slow responses.

Service 2 was configured with a delay of 0.8 seconds, while Services 1 and 3 used the default delay of 0 seconds.

## 3. Monitoring Implementation

A Python monitoring program named `monitor.py` was developed using HTTPX.

The monitor checks all three services approximately every two seconds.

The configuration is:

- Timeout: 1.5 seconds.
- Slow response threshold: 500 milliseconds.
- Monitoring interval: 2 seconds.

The service states are classified as follows:

- **UP:** The service responds within 500 ms.
- **SLOW:** The service responds, but takes more than 500 ms.
- **DOWN:** The service does not respond or returns an HTTP error.

## 4. Experiment: Stopping and Restarting a Service

The monitor was executed for approximately 90 seconds.

During the experiment:
1. All three services initially responded successfully.
2. Service 2 consistently showed SLOW because of its 0.8-second delay.
3. Service 3 was stopped manually using Ctrl+C.
4. The monitor detected the failure and classified Service 3 as DOWN.
5. Service 3 was restarted on port 8003.
6. After restarting, the service briefly showed a slower response and then returned to UP.

### Actual Monitoring Output

```text
[13:04:23] Service 1: UP (4.56 ms) | Service 2: SLOW (804.02 ms) | Service 3: UP (3.50 ms)
[13:04:25] Service 1: UP (3.58 ms) | Service 2: SLOW (804.70 ms) | Service 3: UP (3.45 ms)
[13:04:27] Service 1: UP (3.76 ms) | Service 2: SLOW (804.37 ms) | Service 3: DOWN
[13:04:29] Service 1: UP (4.77 ms) | Service 2: SLOW (803.95 ms) | Service 3: DOWN

[13:04:57] Service 1: UP (4.29 ms) | Service 2: SLOW (805.25 ms) | Service 3: DOWN
[13:04:59] Service 1: UP (4.15 ms) | Service 2: SLOW (803.12 ms) | Service 3: SLOW (539.98 ms)
[13:05:01] Service 1: UP (4.61 ms) | Service 2: SLOW (804.45 ms) | Service 3: UP (3.34 ms)
[13:05:03] Service 1: UP (2.16 ms) | Service 2: SLOW (803.01 ms) | Service 3: UP (2.74 ms)
```

### Explanation

The monitor successfully detected when Service 3 stopped responding and classified it as DOWN.

After restarting the service, it briefly showed SLOW with a response time of 539.98 ms. In the following check, it returned to UP.

This experiment demonstrated that the monitoring system can detect service failures and recovery.

## 5. Improving Failure Detection

A single failed request does not necessarily mean that a service is down. Temporary network problems or delays can cause individual requests to fail.

To reduce false alarms, the monitor was modified to require three consecutive failed checks before declaring a service DOWN.

The new classification is:

- First consecutive failure: SUSPECT (1/3).
- Second consecutive failure: SUSPECT (2/3).
- Third consecutive failure: DOWN.

If a request succeeds, the failure counter is reset to zero.

### Actual Monitoring Output

```text
[13:12:18] Service 1: UP (4.06 ms) | Service 2: SLOW (804.70 ms) | Service 3: UP (4.14 ms)
[13:12:20] Service 1: UP (4.48 ms) | Service 2: SLOW (805.64 ms) | Service 3: UP (3.97 ms)
[13:12:22] Service 1: UP (4.29 ms) | Service 2: SLOW (804.91 ms) | Service 3: SUSPECT (1/3 failures)
[13:12:25] Service 1: UP (4.40 ms) | Service 2: SLOW (804.23 ms) | Service 3: SUSPECT (2/3 failures)
[13:12:27] Service 1: UP (4.06 ms) | Service 2: SLOW (804.37 ms) | Service 3: DOWN (3 consecutive failures)
[13:12:29] Service 1: UP (3.89 ms) | Service 2: SLOW (804.38 ms) | Service 3: DOWN (3 consecutive failures)
```

### Timeout and Trade-offs

The timeout was set to 1.5 seconds, and three consecutive failed checks were required before declaring a service DOWN.

This approach reduces false alarms caused by temporary network failures.

However, there are trade-offs:

- A smaller failure threshold detects outages faster but may produce more false alarms.
- A larger failure threshold reduces false alarms but delays failure detection.
- A shorter timeout detects unresponsive services faster but may incorrectly classify slow services as DOWN.
- A longer timeout gives services more time to respond but delays failure detection.

## 6. Conclusion

This assignment demonstrated how to build a basic health monitoring system using FastAPI and HTTPX.

The monitor successfully:
- Checked three service instances.
- Measured response times.
- Classified services as UP, SLOW, or DOWN.
- Detected service shutdown and recovery.
- Used consecutive failure checks to reduce false alarms.

The experiment showed the importance of response-time thresholds, timeouts, and repeated checks when monitoring distributed services.