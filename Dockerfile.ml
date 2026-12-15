# CPU-first inference image. GPU image must be built from a vendor-matched CUDA base.
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements/requirements-ml-server.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY src/ /app/src/
EXPOSE 8000
CMD ["uvicorn", "src.ai_ecosystem.serving.app:app", "--host", "0.0.0.0", "--port", "8000"]
