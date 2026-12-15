# Stage 08 deployment artifacts

`Dockerfile.ml` and `docker-compose.ml.yml` describe a CPU-first, in-memory inference service. The Compose file intentionally has no database, data volume, credentials, or market-data service. GPU deployment requires a vendor-matched CUDA base image and pinned framework wheel set; this package does not guess those versions. PostgreSQL/TimescaleDB provisioning and central BEHZAD_AI integration are deferred until the next phase as requested.
