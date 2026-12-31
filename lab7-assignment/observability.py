
import json
import logging
import os
import sys
import time
import uuid
from contextvars import ContextVar

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


_request_id = ContextVar("request_id", default=None)


def request_id():
    return _request_id.get()


class JsonFormatter(logging.Formatter):
    def __init__(self, service):
        super().__init__()
        self.service = service

    def format(self, record):
        data = {
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "service": self.service,
            "request_id": getattr(record, "request_id", request_id()),
            "message": record.getMessage(),
        }

        for key in ("method", "path", "status_code",
                    "duration_ms", "attempt", "reason"):
            if hasattr(record, key):
                data[key] = getattr(record, key)

        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)

        return json.dumps(data)


def get_logger(service):
    logger = logging.getLogger(service)
    logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
    logger.handlers.clear()
    logger.propagate = False

    formatter = JsonFormatter(service)

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    logger.addHandler(console)

    log_file = os.getenv("LOG_FILE")
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def error_body(status, message, details=None):
    return {
        "error": {
            "status": status,
            "message": message,
            "request_id": request_id(),
            "details": details or [],
        }
    }


def setup(app, service):
    logger = get_logger(service)

    @app.middleware("http")
    async def observability_middleware(request: Request, call_next):
        incoming_id = request.headers.get("X-Request-ID")
        current_id = incoming_id or uuid.uuid4().hex

        token = _request_id.set(current_id)
        start = time.perf_counter()
        status_code = 500

        try:
            response = await call_next(request)
            status_code = response.status_code

        except Exception:
            logger.exception("Unexpected server error")
            response = JSONResponse(
                status_code=500,
                content=error_body(500, "Internal server error"),
            )

        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        response.headers["X-Request-ID"] = current_id

        logger.info(
            "Request completed",
            extra={
                "request_id": current_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": duration_ms,
            },
        )

        _request_id.reset(token)
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request, exc):
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(exc.status_code, str(exc.detail)),
            headers={"X-Request-ID": request_id() or ""},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request, exc):
        problems = [
            {
                "field": ".".join(str(part) for part in error["loc"]),
                "message": error["msg"],
            }
            for error in exc.errors()
        ]

        return JSONResponse(
            status_code=422,
            content=error_body(422, "Validation failed", problems),
            headers={"X-Request-ID": request_id() or ""},
        )
