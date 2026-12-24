# Stage 08 — Real-source readiness profiling

The read-only profiler inspects both source-backed market tables in the central SQLite database:

- `market_observations`: instrument / observation-type / source groups, timestamp quality, invalid JSON, and nested numeric field-path coverage.
- `market_history_records`: instrument / source / source-calendar groups, source-native date shape, normalized numeric-field coverage, malformed normalized JSON, whole-table field coverage for OHLCV/value/trade-count/units/currency, and quality/adjustment status distributions.

The daily-history path is deliberately conservative. TSETMC's stored eight-digit date is reported as an unverified source-native value. The profiler does not convert it to Gregorian/Jalali, assign a timezone, infer a trading calendar, or claim that daily-history rows are training-ready. Feature candidates are not automatically selected as model inputs, and no target is inferred.

- No database is created and no migration is applied.
- No rows are inserted, updated, deleted, imputed, or fabricated.
- No raw market payload values are printed in the report.
- A target must be selected explicitly after reviewing its economic meaning, units, timing, and leakage risk.
- Training and out-of-sample evaluation remain blocked until a real source group and explicit, validated market-time mapping are available.

Run from the project root (the profiler opens the selected database read-only):

```bash
python scripts/stage08_market_data_preflight.py --database "$BEHZAD_AI_DB_PATH" --output reports/stage08_source_readiness.json
```

`field_coverage` is calculated over every row in `market_history_records`, not only the per-group sample. `quality_status_distribution` and `adjustment_status_distribution` report the stored categories without reclassifying records. Missing units/currency remain missing; no defaults are inferred. The report file is a separate filesystem output and is not written into SQLite.

The report includes separate `observation_count` and `history_record_count` fields. `SOURCE_PRESENT_MAPPING_REVIEW_REQUIRED` means data exists for review; it does not mean source acceptance or model-training acceptance has passed.


## Cross-layer batch 01 — central storage, identity, contracts and temporal ML

The market-data contract service now uses the central `Database` gateway. Constructing the service has no filesystem or schema side effects; schema ownership belongs to the numbered migration chain. Migration `0034_market_data_contract_registry.sql` is committed but NOT applied to any operational database.

Instrument existence checks prefer the stable `instrument_identity_registry`, with a legacy `instruments` fallback. Unknown identities are not generated automatically.

Chronological ML holdout now accepts an explicit non-negative `gap`. Gap rows are excluded from both train and test and returned as `gap_indices`. This reduces boundary leakage risk but does not itself establish a valid target, source-time semantics, or training readiness.
