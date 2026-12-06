import time
import uuid
import statistics
import httpx
from datetime import date, timedelta

URL = "http://127.0.0.1:8001/exams"

durations = []
results = []

for i in range(1, 51):
    exam = {
        "exam_id": f"EXAM-{1000 + i}",
        "course_code": "COMP1234",
        "day": (date.today() + timedelta(days=i)).isoformat(),
        "start_hour": 10,
        "end_hour": 12,
        "students": 80,
    }

    request_id = str(uuid.uuid4())
    headers = {"X-Request-ID": request_id}

    start = time.perf_counter()

    try:
        response = httpx.post(
            URL,
            json=exam,
            headers=headers,
            timeout=30,
        )
        status = response.status_code
    except httpx.RequestError as error:
        status = "ERROR"
        print(f"Request {i} failed: {error}")

    duration = (time.perf_counter() - start) * 1000

    durations.append(duration)
    results.append({
        "request": i,
        "request_id": request_id,
        "status": status,
        "duration_ms": round(duration, 2),
    })

    print(
        f"Request {i}: "
        f"status={status}, "
        f"duration={duration:.2f} ms, "
        f"request_id={request_id}"
    )

sorted_durations = sorted(durations)

p50 = statistics.median(sorted_durations)
p95 = sorted_durations[round(0.95 * (len(sorted_durations) - 1))]

print("\n========== SUMMARY ==========")
print(f"Total requests: {len(results)}")
print(f"Successful requests: {sum(r['status'] == 201 for r in results)}")
print(f"P50 duration: {p50:.2f} ms")
print(f"P95 duration: {p95:.2f} ms")
