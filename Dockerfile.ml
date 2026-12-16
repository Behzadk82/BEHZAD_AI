# CPU-first persistent Stage 08 API backed by the existing central SQLite database.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    BEHZAD_AI_DB_PATH=/data/behzad_ai.sqlite3 \
    BEHZAD_AI_BUSY_TIMEOUT_MS=30000

WORKDIR /app

COPY requirements/requirements-ml-server.txt /app/requirements-ml-server.txt
RUN pip install --no-cache-dir --requirement /app/requirements-ml-server.txt

COPY src/ /app/src/
COPY database/schema/ /app/database/schema/

RUN mkdir -p /data /app/models/stage08

VOLUME ["/data", "/app/models"]
EXPOSE 8000

CMD ["uvicorn", "src.ai_ecosystem.serving.project_app:app", "--host", "0.0.0.0", "--port", "8000"]
