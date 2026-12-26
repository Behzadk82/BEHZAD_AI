# Coordinated Batch 17 — data quality, canonicalization and point-in-time feature store

## Five implementation areas

1. **Multi-dimensional data quality** — completeness, numeric validity, timestamp validity, source lineage, duplicate keys, chronological consistency and freshness; invalid rows remain in quarantine with reason codes.
2. **Financial value canonicalization** — explicit currency, unit, scale, period and publication/receipt/processing timestamps; scales are normalized without FX conversion; availability is the latest relevant system/publication timestamp.
3. **Versioned feature schemas** — immutable schema hashes and compatibility checks; additive changes are allowed, feature removal/type/unit changes are breaking.
4. **Point-in-time feature snapshots** — availability computed from supplied publication/observation/receipt/processing timestamps; future records excluded; same-time conflicting values block the snapshot; no imputation.
5. **In-memory feature store and API/dashboard** — schema-gated snapshots with hash verification, instrument identity and as-of constraints; POST /data/quality-profile and POST /data/feature-snapshot/preview are read-only; Persian RTL panel presents both outputs.

## Main files

- src/data/quality_profile.py
- src/data/canonicalization.py
- src/data/feature_schema.py
- src/data/feature_snapshot.py
- src/data/feature_store.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_feature_data_quality_batch17.py
- frontend/src/FeatureDataQualityPanel.tsx
- frontend/src/feature-data-quality.css
- frontend/src/main.tsx

## Safety

- Feature store is process-local and NOT durable; no new DB or migration.
- Preview APIs are in-memory and perform no persistence.
- Currency conversion is not performed.
- Future records, naive timestamps and same-time conflicts are not silently accepted.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Live data and production model training: NOT_RUN.
- Termux/device and deployment: NOT_RUN.
- Real order execution: NOT_SUPPORTED.
- Canonical 240-task master list: unchanged.
- CI: pending exact Batch 17 PR head.
