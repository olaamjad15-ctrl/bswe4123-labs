
"""Monitor three health-check services."""

import time
from datetime import datetime

import httpx

# The three services we want to monitor
SERVICES = {
    "Service 1": "http://127.0.0.1:8001/health",
    "Service 2": "http://127.0.0.1:8002/health",
    "Service 3": "http://127.0.0.1:8003/health",
}

TIMEOUT = 1.5
SLOW_THRESHOLD_MS = 500



def check_service(client, name, url):
    """Check one service and return its result."""
    start_time = time.perf_counter()

    try:
        response = client.get(url)
        elapsed_ms = (time.perf_counter() - start_time) * 1000

        response.raise_for_status()

        if elapsed_ms > SLOW_THRESHOLD_MS:
            return "SLOW", elapsed_ms

        return "UP", elapsed_ms

    except (httpx.RequestError, httpx.HTTPStatusError):
        return "FAIL", None





def main():
    """Monitor all services every two seconds."""
    print("Health Monitor Started. Press Ctrl+C to stop.")

    with httpx.Client(timeout=TIMEOUT) as client:
        failure_counts = {
            name: 0 for name in SERVICES
        }

        try:
            while True:
                round_start = time.perf_counter()
                timestamp = datetime.now().strftime("%H:%M:%S")

                results = []

                for name, url in SERVICES.items():
                    status, elapsed_ms = check_service(client, name, url)

                    if status == "FAIL":
                        failure_counts[name] += 1

                        if failure_counts[name] >= 3:
                            result = f"{name}: DOWN (3 consecutive failures)"
                        else:
                            result = (
                                f"{name}: SUSPECT "
                                f"({failure_counts[name]}/3 failures)"
                            )

                    else:
                        failure_counts[name] = 0

                        if status == "SLOW":
                            result = f"{name}: SLOW ({elapsed_ms:.2f} ms)"
                        else:
                            result = f"{name}: UP ({elapsed_ms:.2f} ms)"

                    results.append(result)

                print(f"[{timestamp}] " + " | ".join(results))

                elapsed = time.perf_counter() - round_start
                time.sleep(max(0, 2 - elapsed))

        except KeyboardInterrupt:
            print("\nHealth Monitor Stopped.")


if __name__ == "__main__":
    main()

