# Stage 08 — Final integration layer

## Scope
This integration layer connects the Stage 08 AI/ML capability package to the existing BEHZAD_AI central SQLite database. It does not create a separate database and does not change existing migration files.

## Data contract
Training observations are read from `market_observations`. The operator must explicitly supply `instrument_id`, `observation_type`, `feature_keys`, and `target_key`. Dotted keys are supported for nested JSON payloads. The loader orders rows by observation/fetch time, preserves source IDs and observation IDs, calculates a dataset fingerprint, and rejects incomplete/non-finite values by default. `drop_rows` is available only as an explicit policy. It never invents target values or infers future labels.

## Model lifecycle
`Stage08ProjectIntegration.train_from_market_observations` performs a chronological holdout, generates model card/metrics, stores the trusted local model artifact under `models/stage08/`, calculates its SHA-256, and writes model metadata and evaluation results through the existing `QuantAISentimentService` into `quant_ai_sentiment_artifacts`. Monitoring records use the same central artifact store. The dashboard adapter reads this persisted registry.

Model artifacts use Python pickle and must be treated as trusted local files only. The loader enforces that paths remain under `models/stage08/` and verifies SHA-256 before deserialization. Never load user-supplied or externally downloaded pickle files.

## Termux policy
The package does not bulk-install ML libraries. The Termux core path uses the existing Python environment and installed optional dependencies. Heavy DL, GPU, distributed, and cloud components remain classified by their runtime profile; their presence in the catalog is not proof of installation or operational readiness.

## Acceptance boundaries
- Unit/integration tests validate the adapter and database persistence using isolated test databases; this is not evidence of live market-data acceptance.
- `scripts/stage08_market_data_preflight.py` reports actual observation coverage in the user's central database.
- A real training run requires a verified instrument, observation type, explicit feature/target mapping, sufficient real observations, and a compatible estimator.
- Stage 08 remains `IN_PROGRESS` until real-source training/evaluation evidence is recorded and the server/frontend deployment gate is completed in its appropriate infrastructure environment.
- SQLite remains the sole active Termux database. PostgreSQL/TimescaleDB are future server infrastructure only.

## API and dashboard boundary
`src/ai_ecosystem/serving/project_app.py` exposes persisted model telemetry and monitoring through FastAPI. `frontend_stage08/src/ModelHealthDashboardContainer.tsx` fetches `/models` and supplies the existing presentational dashboard. The frontend build and API deployment must be executed in the supported Linux/server environment; installation on Termux alone does not satisfy this gate.
