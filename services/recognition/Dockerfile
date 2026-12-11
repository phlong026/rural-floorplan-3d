FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    RECOGNITION_DATA_DIR=/var/lib/rural-floorplan-recognition

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 appuser \
    && mkdir -p /var/lib/rural-floorplan-recognition \
    && chown -R appuser:appuser /var/lib/rural-floorplan-recognition /app

COPY app ./app
COPY vendor ./vendor

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
