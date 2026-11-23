# BSWE 4123 -- Distributed Software Systems Laboratory

## Lab 1: Setting Up and First Contact with Distribution

**Student name:** \[Enter your name\]\
**Partner name:** \[Enter partner name, or write "Not available -- local
simulation used"\]\
**Date:** \[Enter submission date\]

------------------------------------------------------------------------

## 1. Objectives

The objectives of this lab were to:

-   Set up a reproducible Python development environment.
-   Create and run a simple REST service using FastAPI.
-   Send HTTP requests from a client to the service.
-   Measure response times and observe latency.
-   Estimate the clock offset between a client and a server.
-   Observe connection failures, slow responses, and timeout behavior.

## 2. Environment and Project Setup

The work was completed on Windows 11 using PowerShell.

  Component          Details
  ------------------ ------------------------------
  Operating system   Windows 11
  Python             Python 3.14.10
  Git                git version 2.56.0.windows.4
  Docker             Docker version 29.9.3
  Framework          FastAPI
  ASGI server        Uvicorn
  HTTP client        HTTPX

The project repository was created on GitHub:

https://github.com/olaamjad15-ctrl/bswe4123-labs

The project structure was:

``` text
bswe4123-labs/
├── .gitignore
├── requirements.txt
├── .venv/                 # excluded from Git
└── lab1/
    ├── service.py
    ├── client.py
    ├── measure.py
    └── README.md
```

A Python virtual environment was created and activated to isolate the
project dependencies. The required packages were installed using
`requirements.txt`:

``` text
fastapi
uvicorn[standard]
httpx
```

The `.gitignore` file contains:

``` text
.venv/
__pycache__/
```

This prevents the virtual environment and Python cache files from being
uploaded to GitHub.

Docker was also checked successfully using `docker --version` and
`docker run hello-world`.

## 3. Experiment 1 -- First Client--Server Communication

### 3.1 Service

A FastAPI service was created in `lab1/service.py`. It exposes a
`GET /info` endpoint that returns:

-   The server host name.
-   The server's current time in UTC.

The endpoint also accepts an optional `delay` parameter. This parameter
allows the service to wait before responding, which is useful for
simulating a slow server.

The service was started with:

``` powershell
uvicorn service:app --host 0.0.0.0 --port 8000
```

The endpoint was tested successfully through the FastAPI Swagger
interface at:

``` text
http://localhost:8000/docs
```

The request returned HTTP 200 OK.

### 3.2 Client

The client in `lab1/client.py` sends a request to `/info`, reads the
JSON response, and calculates:

-   Round-trip time (RTT).
-   An estimated clock offset between the client and server.

The client was run using:

``` powershell
python client.py http://localhost:8000
```

Two successful local runs produced the following observations:

  Run        RTT   Estimated offset
  ----- -------- ------------------
  1       5.1 ms            -0.2 ms
  2       4.5 ms            -0.1 ms

The service responded with the host name `Ola-Amjad`.

### 3.3 Understanding

The client does not need to know the server's internal source code. It
only needs to know the service address and the expected API interface.
Similarly, the server does not need to know how the client program is
implemented. They exchange information through HTTP requests and
responses.

## 4. Experiment 2 -- Running a Second Server Instance

A partner machine was not available during this session. Therefore, the
local alternative described in the lab handout was used: two instances
of the same service were run on the same computer using different ports.

-   Server 1: `http://localhost:8000`
-   Server 2: `http://localhost:8001`

The second instance was started with:

``` powershell
uvicorn service:app --host 0.0.0.0 --port 8001
```

The client successfully contacted Server 2:

``` powershell
python client.py http://localhost:8001
```

Observed result:

  Metric                  Result
  ------------------ -----------
  Server host          Ola-Amjad
  RTT                     2.2 ms
  Estimated offset       -0.3 ms

This confirmed that the client could communicate with a second service
instance by changing the destination port, without changing the client
code.

**Limitation:** This was a local simulation using `localhost`; it did
not measure communication between two separate computers over a physical
network.

## 5. Experiment 3 -- Measuring Response Times

The `measure.py` program was used to send 100 requests to each local
server instance and record response times.

### 5.1 Server 1 -- Port 8000

Command:

``` powershell
python measure.py http://localhost:8000 100
```

Result:

``` text
Succeeded: 100 of 100   Failed: 0
p50 = 1.2 ms   p95 = 2.1 ms   max = 2028.6 ms
```

### 5.2 Server 2 -- Port 8001

Command:

``` powershell
python measure.py http://localhost:8001 100
```

Result:

``` text
Succeeded: 100 of 100   Failed: 0
p50 = 1.2 ms   p95 = 2.0 ms   max = 2014.2 ms
```

### 5.3 Comparison

  Metric             Server 1 (8000)   Server 2 (8001)
  ---------------- ----------------- -----------------
  Total requests                 100               100
  Successful                     100               100
  Failed                           0                 0
  p50                         1.2 ms            1.2 ms
  p95                         2.1 ms            2.0 ms
  Maximum                  2028.6 ms         2014.2 ms

### 5.4 Discussion

Both server instances successfully handled all 100 requests. Their p50
and p95 measurements were very close, which indicates similar observed
response-time behavior in this local test.

The maximum response time was much higher than p50 and p95 for both
instances. This suggests that a small number of requests experienced
unusually long delays. Possible causes include operating-system
scheduling, CPU activity, or other temporary system delays. The
measurements alone do not identify the exact cause.

The p95 value is useful because it describes the response time within
which 95% of requests completed. An average alone can hide slow requests
in the tail of the response-time distribution.

Because both instances ran on the same computer, these results should
not be interpreted as a comparison of network performance between two
machines.

## 6. Experiment 4 -- Estimating Clock Offset

The client was run three times against Server 2:

``` powershell
python client.py http://localhost:8001
```

The results were:

  Trial        RTT   Estimated offset
  ------- -------- ------------------
  1         1.7 ms            +0.1 ms
  2         3.8 ms            -0.1 ms
  3         3.0 ms            -0.0 ms

The estimated offset was close to zero in all three trials. A positive
offset means the server clock appeared ahead of the client's estimated
midpoint; a negative offset means it appeared behind.

This is only an estimate. The calculation assumes that the request and
response travel times are approximately symmetric. Network delays may be
asymmetric, so this method is not an accurate clock synchronization
protocol. Protocols such as NTP are designed for clock synchronization
in networked systems.

## 7. Experiment 5 -- Partial Failures and Timeouts

### 7.1 Experiment 5a -- Stopping the Service

Server 2 was stopped using `Ctrl+C` in its PowerShell window. The client
then attempted to contact it:

``` powershell
python client.py http://localhost:8001
```

The request failed with:

``` text
httpx.ConnectError: [WinError 10061]
No connection could be made because the target machine actively refused it
```

This is a connection-refused error. It occurred because no service was
listening on port 8001 when the client attempted to connect.

### 7.2 Experiment 5b -- Slow Server Without a Timeout

Server 2 was restarted. The measurement program was then run with two
requests, no timeout limit, and a five-second server delay:

``` powershell
python measure.py http://localhost:8001 2 none 5
```

Observed result:

``` text
Succeeded: 2 of 2   Failed: 0
p50 = 6050.2 ms   p95 = 8870.0 ms   max = 7094.6 ms
```

Both requests completed successfully because the client was allowed to
wait for the server's delayed response.

**Statistical note:** Only two requests were measured. The reported p95
is an interpolation-based estimate and can exceed the observed maximum
for such a small sample. It should not be interpreted as a measured
response time greater than the maximum observation. A larger sample is
needed for meaningful percentile analysis.

### 7.3 Experiment 5c -- Slow Server With a Two-Second Timeout

The same two requests were repeated, but the client timeout was set to
two seconds while the server delay remained five seconds:

``` powershell
python measure.py http://localhost:8001 2 2 5
```

Observed result:

``` text
request 1: no answer within 2.0 s
request 2: no answer within 2.0 s

Succeeded: 0 of 2   Failed: {'timeout': 2}
```

Both requests timed out because the client stopped waiting after two
seconds, before the server's five-second delay had elapsed.

### 7.4 Comparison and Discussion

  Test                        Client timeout   Server delay   Successful   Failed
  ------------------------- ---------------- -------------- ------------ --------
  No-timeout test                       None      5 seconds            2        0
  Two-second timeout test          2 seconds      5 seconds            0        2

A timeout does not prove that the server has failed. It only means that
the client did not receive a response within its configured waiting
period. The server may still be processing the request and may complete
it later.

This demonstrates a partial-failure challenge in distributed systems: a
client may be unable to distinguish a failed server from a slow server
or a delayed network.

## 8. Answers to Lab Questions

### 8.1 What does the client know about the server, and what does the server know about the client?

The client knows the server's address, port, and API endpoint it needs
to call. It receives information returned by the service, such as the
host name and server time. It does not need to know the server's
internal implementation.

The server receives and processes the client's request, but it does not
need to know how the client application is written.

### 8.2 Why can p95 be greater than p50?

p50 is the median response time, while p95 represents a slower point
near the tail of the response-time distribution. If a small number of
requests are slower, p95 can be greater than p50. This helps reveal
latency experienced by slower requests that an average may hide.

### 8.3 Why is a timeout not proof that the server has failed?

A timeout only indicates that no response arrived before the client's
deadline. The server may still be running, processing the request, or
its response may be delayed by the network.

### 8.4 What is the difference between connection refused and timeout?

Connection refused means the connection attempt was rejected, commonly
because no service is listening on the target port. A timeout means the
client waited for a response or connection until its configured time
limit expired without receiving one.

### 8.5 Why is clock offset only an estimate?

The calculation uses the midpoint between the client's send and receive
times and assumes approximately equal request and response transit
times. If the two directions have different delays, the estimated offset
may be inaccurate.

## 9. Conclusion

This lab provided practical experience with basic distributed-system
communication and failure behavior. A REST service was created using
FastAPI, and a client communicated with it using HTTPX. Response times,
clock-offset estimates, connection failures, and timeout behavior were
observed.

The experiments showed that successful communication depends on service
availability and network behavior, and that a slow response is not
necessarily the same as a failed service. They also demonstrated why
latency percentiles and timeout configuration are important when
designing distributed applications.

## 10. Reproducibility

To reproduce the main local experiments:

1.  Activate the virtual environment.
2.  Start Server 1 on port 8000.
3.  Start Server 2 on port 8001 in a second terminal.
4.  Run `client.py` against either port.
5.  Run `measure.py` with the required request count, timeout, and delay
    parameters.
6.  Stop Server 2 to observe connection refusal.
7.  Restart Server 2 and compare the no-timeout and two-second-timeout
    tests.

Example commands:

``` powershell
# Terminal 1 – Server 1
uvicorn service:app --host 0.0.0.0 --port 8000

# Terminal 2 – Server 2
uvicorn service:app --host 0.0.0.0 --port 8001

# Terminal 3 – Client and measurements
python client.py http://localhost:8001
python measure.py http://localhost:8000 100
python measure.py http://localhost:8001 100
python measure.py http://localhost:8001 2 none 5
python measure.py http://localhost:8001 2 2 5
```
