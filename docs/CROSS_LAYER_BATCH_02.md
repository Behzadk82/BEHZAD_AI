# Cross-layer coordinated upgrade — Batch 02

Date: 2026-12-25  
Branch: `agent/coordinated-batch-02`  
Base: `agent/stage08-readonly-profiler`

This batch advances five connected product areas together. It does not replace or renumber any canonical task.

## 1. Data acquisition boundary

`JsonHttpClient` now accepts `max_response_bytes` (default 16 MiB). It rejects a declared Content-Length above the configured limit before reading and reads at most limit + 1 bytes to detect oversized responses when Content-Length is absent or inaccurate. Existing retry and JSON parsing behavior is retained.

Acceptance: bounded read and oversized-response regression tests. Live provider calls remain NOT_RUN.

## 2. Codal fundamental-data mapping

`src/core/codal_concepts.py` now routes database operations through the central `Database` gateway. Read-only label resolution uses `connect_readonly()`; writes remain explicit operations through the gateway. Exact Persian label normalization remains conservative, and only mappings marked verified are applied. No fuzzy mapping or auto-classification was introduced.

Acceptance: path-based compatibility and injected Database-object tests. No operational SQLite file was opened or changed by this GitHub update.

## 3. Indicator calculation contract

The indicator service now requires mapping-shaped inputs and parameters and a non-empty timeframe. Numeric outputs are normalized to floats; booleans, non-numeric values and non-finite numbers are rejected before persistence. Null warm-up values remain null.

Acceptance: regression tests cover booleans, timeframe validation and numeric normalization.

## 4. AI/ML temporal workflow

`train_chronological` now exposes the purge `gap` parameter to the caller and returns `gap_indices` and `gap` with the split metadata. Gap rows are excluded from both training and test sets by the existing chronological splitter. This does not bypass source acceptance, target definition, timestamp semantics, or out-of-sample review.

Acceptance: workflow-level test checks the exact train/gap/test boundaries.

## 5. API and dashboard integration

`GET /models` now returns a `models` array with the field names consumed by the React dashboard. The dashboard rejects malformed API payloads rather than silently presenting an empty model list. Prediction requests enforce bounded row counts, consistent non-empty feature width, and finite numeric inputs. Health output explicitly reports in-memory registry mode, disabled persistence, disconnected market data, and disabled real-order submission.

Acceptance: endpoint contract and invalid-payload regression tests. Container smoke/build remain CI gates.

## Safety and status

- No database migration was run.
- No operational SQLite database was opened or modified.
- No raw market data was moved or deleted.
- No trading account connection or real-order submission was introduced.
- The canonical 240-task master list was not modified.
- CI: PENDING until the workflow run completes.
- Termux/device verification: NOT_RUN.


## Persistent API and dashboard runtime correction

The Docker image starts `src.ai_ecosystem.serving.project_app:app`. The project therefore also updates the actual persistent API path rather than relying only on the separate optional in-memory inference app:

- Stage 08 source inventory and dataset loading use `Database.execute_readonly`.
- Dashboard snapshots use read-only SQLite connections, validate the result limit (1–500), and fetch only the newest monitoring artifact per model.
- Persistent API health uses `read_only_health_check`; it reports that a full integrity scan was not performed rather than opening a write-capable connection.
- The purge gap is propagated through `Stage08ProjectIntegration.train_from_market_observations` to the chronological workflow.
- Regression tests cover read-only query use, bounded dashboard results, API health semantics, and gap propagation through the persisted integration.

The separate `serving.app` remains an optional in-memory inference API; it is not the Docker persistent API entrypoint.
