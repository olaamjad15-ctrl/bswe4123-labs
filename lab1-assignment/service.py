
"""Lab Assignment 1 - Health monitoring service."""

import socket
import time
import os
from datetime import datetime, timezone

from fastapi import FastAPI

app = FastAPI(title="Lab 1 Health Service")

# Record the service start time
START_TIME = time.monotonic()
HEALTH_DELAY = float(os.getenv("HEALTH_DELAY", "0"))


@app.get("/info")
def info(delay: float = 0.0):
    """Return the host name and server clock."""
    if delay > 0:
        time.sleep(delay)

    return {
        "host": socket.gethostname(),
        "server_time": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/health")
def health():
    """Return service health and uptime."""
    if HEALTH_DELAY > 0:
        time.sleep(HEALTH_DELAY)

    uptime = time.monotonic() - START_TIME

    return {
        "status": "ok",
        "uptime_seconds": round(uptime, 2)
    }
