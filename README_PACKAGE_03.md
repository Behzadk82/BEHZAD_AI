# BEHZAD_AI — PACKAGE 03: Technical Analysis

**Package:** `PACKAGE_03_TECHNICAL_ANALYSIS`

This is an additive Stage 03 package for the existing BEHZAD_AI project. It does not create a second core, configuration, or database. It preserves the central SQLite database and adds no database migration; provenance is stored inside the existing `technical_analysis_runs.result_json` record.

## Scope

- Trend and price-action context; multi-timeframe comparison.
- Swing highs/lows and HH/HL/LH/LL market structure.
- Candlestick and chart-pattern descriptors.
- Support/resistance, breakouts, false breakouts, pullbacks and price gaps.
- Fibonacci, Gann, Andrews Pitchfork and price channels.
- Elliott Wave and Harmonic pattern candidate analysis.
- BOS/CHoCH, supply/demand, FVG, liquidity pools and order-block candidates.
- Volume Price Analysis, divergence/convergence and price cycles.
- Stable independent capability IDs and per-output acceptance references.
- Mandatory provenance for the service/orchestration API: `data_id`, `source_id`, timezone-aware `source_timestamp`, `input_period.start/end`, and a source-status label.
- Per-output lineage: capability ID, data ID, source ID, timestamp, input period, input hash and output hash.

## Install in Termux

Extract the ZIP into the existing project root, then run:

```bash
python INSTALL_PACKAGE_03.py
```

The installer checks the existing project and central database, creates a SQLite-safe backup plus backups of replaced files, installs the payload, runs Stage 03 tests, does not modify the database schema, and verifies the existing central database and technical-analysis table. On failure it restores the backed-up files and database.

## Provenance contract

```python
provenance = {
    "data_id": "DATASET-IDENTIFIER",
    "source_id": "SOURCE-IDENTIFIER",
    "source_timestamp": "2026-01-02T10:00:00+00:00",
    "input_period": {"start": "2025-12-01", "end": "2026-01-02"},
    "source_status": "provided_unverified",
}
```

`source_status` accepts `provided_unverified`, `test_fixture`, or `awaiting_source`. The package does not promote caller-provided metadata to verified-source status.

## Important data limitation

Live TSETMC/Codal and other external source connectivity is intentionally deferred until the end of the project, as instructed. Therefore real-market-data acceptance for Elliott, Harmonic, Gann, Andrews Pitchfork and operational database output remains `Awaiting_source`. Included labeled test fixtures are synthetic unit-test fixtures and are explicitly **not** represented as real market data. No prices or market events are fabricated for operational outputs.

## API

Pure calculations remain available through `src.technical_analysis.engine.analyze_price_action`. For tracked, persisted analysis use `TechnicalAnalysisService.analyze(..., provenance=...)`; provenance is mandatory for this service API.

```bash
python -m src.technical_analysis.cli catalog
python -m src.technical_analysis.cli health
python -m pytest -q tests/test_technical_analysis.py tests/test_stage03_registry.py tests/test_stage03_provenance.py
```

No buy/sell signals or investment recommendations are generated.
