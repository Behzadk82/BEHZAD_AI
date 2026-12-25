# Coordinated Batch 13 — dataset acceptance and temporal integrity

## Five implementation areas

1. **Dataset acceptance gate** — validate stable instrument identity, source lineage, feature schema, finite numeric matrix, timezone-aware feature/target timestamps, target-after-feature chronology, target horizon and source-provided target-row alignment.
2. **Explicit evidence controls** — source authorization, source calendar verification and price-basis verification are independent required flags. Missing evidence blocks training/promotion; operator flags are not treated as independent proof.
3. **Reproducible dataset manifest** — produce a deterministic SHA-256 manifest with dataset hash, schema, source IDs, target definition/horizon, price basis, time coverage and acceptance evidence.
4. **Horizon-purged temporal evaluation** — holdout and expanding walk-forward wrappers enforce a purge gap at least equal to target horizon and expose fold boundaries.
5. **API and Persian RTL dashboard** — POST /research/dataset-acceptance validates caller-supplied JSON in memory and returns acceptance plus manifest; the dashboard panel displays blockers and evidence status.

## Files

- src/ai_ecosystem/data_acceptance.py
- src/ai_ecosystem/temporal_validation.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_stage08_dataset_acceptance_batch13.py
- frontend/src/DatasetAcceptancePanel.tsx
- frontend/src/dataset-acceptance.css
- frontend/src/main.tsx

## Safety

- Dataset endpoint: in-memory validation only; persistence disabled.
- No market source is fetched and no dataset is inferred from incomplete OHLCV metadata.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Migration: NOT_APPLIED.
- Termux/device and dashboard deployment: NOT_RUN.
- Real order execution: NOT_SUPPORTED.
- Canonical 240-task master list: unchanged.
- CI: pending on the exact Batch 13 PR head.
