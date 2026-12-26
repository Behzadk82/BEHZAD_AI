# Coordinated Batch 14 — raw capture, staging, quarantine and replay

## Five implementation areas

1. **Raw source envelope** — capture source ID, sanitized endpoint, timezone-aware fetch time, HTTP status, content type, redacted request parameters, response size, canonical payload SHA-256 and envelope-integrity SHA-256. Query strings and nested secrets are not persisted.
2. **Explicit staging mapper** — map source-native fields to supported canonical fields using a named mapping version. Instrument identity and observed_at are mandatory; timestamps require timezone; OHLCV values are finite and relationship-checked.
3. **Quarantine and quality metadata** — invalid rows are retained with reason codes; incomplete unit/currency/adjustment metadata remains unknown and produces warnings rather than inferred values.
4. **Deterministic replay and central persistence** — offline replay verifies payload and envelope hashes; staged records can be passed only to an injected existing MarketDataContractService. Per-record commits are idempotent and partial outcomes are explicit.
5. **API/dashboard staging preview** — POST /data/stage-preview returns staged and quarantined records in memory; Persian RTL panel displays counts and reason codes. Preview does not persist.

## Main files

- src/data/ingestion_pipeline.py
- src/core/market_data_contracts.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_data_ingestion_pipeline_batch14.py
- frontend/src/SourceStagingPanel.tsx
- frontend/src/source-staging.css
- frontend/src/main.tsx

## Persistence boundary

The staging preview never opens SQLite. Durable persistence is available only through an explicitly injected existing MarketDataContractService. No new database, schema, migration or alternate connection manager is created. The gateway commits records individually; a failure after earlier inserts is reported as partial and safe to replay through existing content-hash deduplication.

## Safety and acceptance

- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Migration: NOT_APPLIED.
- Live provider requests: NOT_RUN.
- Real source semantics and permissions: AWAITING_REVIEW.
- Termux/device and deployment: NOT_RUN.
- Real order execution: NOT_SUPPORTED.
- Canonical 240-task master list: unchanged.
- CI: pending exact Batch 14 PR head.
