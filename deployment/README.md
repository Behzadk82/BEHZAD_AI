# Stage 08 — persistent API deployment

The CPU-first container serves the persistent Stage 08 API from
`src.ai_ecosystem.serving.project_app:app`. It does not use the in-memory
registry and does not create a second database.

## Runtime contract

- Existing central SQLite file: `../database/behzad_ai.sqlite3` on the host.
- Container database path: `/data/behzad_ai.sqlite3`.
- Model artifacts: host `../models/`, mounted at `/app/models/`.
- Required existing tables: `market_observations` and
  `quant_ai_sentiment_artifacts`.
- The container does not run migrations or initialize an empty database.
- The API binds to host loopback on port 8000. Put a TLS-enabled reverse proxy
  in front of it before exposing it beyond the host.
- Market-data collection remains a separate ingestion workflow; this API
  reads the central model registry and writes monitoring artifacts.

## Start

From the repository root, after verifying that the central SQLite file exists
and contains the required tables:

```bash
docker compose -f deployment/docker-compose.ml.yml build
docker compose -f deployment/docker-compose.ml.yml up -d
docker compose -f deployment/docker-compose.ml.yml ps
```

Check readiness:

```bash
curl --fail http://127.0.0.1:8000/health
curl --fail http://127.0.0.1:8000/models
```

A missing database or required table returns HTTP 503; no empty replacement
database is silently created.

## GPU

GPU deployment requires a vendor-matched CUDA base image and pinned framework
wheels. This CPU image does not guess CUDA compatibility.
