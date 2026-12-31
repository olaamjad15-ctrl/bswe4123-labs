FROM python:3.14-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY exam_scheduler.py .
COPY room_booking_service.py .
COPY notifier.py .
COPY timetable_service.py .
COPY messaging.py .
COPY observability.py .

RUN useradd --create-home appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8101

CMD ["python", "-m", "uvicorn", "exam_scheduler:app", "--host", "0.0.0.0", "--port", "8101"]
