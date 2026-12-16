# Stage 08 — persistent API and dashboard deployment

The CPU-first API serves the persistent Stage 08 model registry from
`src.ai_ecosystem.serving.project_app:app`. The dashboard is a static React
build served by Nginx. Neither service creates a second database.

## Runtime contract

- Existing central SQLite file: `../database/behzad_ai.sqlite3` on the host.
- Container database path: `/data/behzad_ai.sqlite3`.
- Model artifacts: host `../models/`, mounted at `/app/models/`.
- Required existing tables: `market_observations` and
  `quant_ai_sentiment_artifacts`.
- The API container does not run migrations or initialize an empty database.
- API is bound to host loopback on port 8000; dashboard is bound to loopback
  on port 8080.
- The dashboard proxies `/health` and `/models` to the persistent API.
- Market-data collection remains a separate ingestion workflow.
- External exposure requires a TLS reverse proxy and deployment-specific
  access controls.

## Build and start

From the repository root, after verifying that the central SQLite file exists
and contains the required tables:

```bash
docker compose -f deployment/docker-compose.ml.yml build
docker compose -f deployment/docker-compose.ml.yml up -d
docker compose -f deployment/docker-compose.ml.yml ps
```

Open the dashboard at `http://127.0.0.1:8080`.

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
