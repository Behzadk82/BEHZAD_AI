# Stage 08 — Real-source readiness profiling

This addition profiles only existing rows in the central `market_observations` table. It reports instrument / observation-type / source groups, timestamp quality, invalid JSON counts, and nested numeric field-path coverage. It does not expose payload values.

- No database is created and no migration is applied.
- No rows are inserted, updated, deleted, imputed, or fabricated.
- Numeric field paths are mapping candidates only; they are not automatically assigned as features or targets.
- A target must be selected explicitly by the project owner after reviewing its meaning, units, timing, and leakage risk.
- Training and out-of-sample evaluation remain blocked until a real source group and explicit mapping are available.

Run from the project root:

```bash
python scripts/stage08_source_readiness.py --project-root "$PWD"
```

The installer also writes `PROJECT_CONTROL/STAGE08_SOURCE_READINESS_REPORT.json`.
