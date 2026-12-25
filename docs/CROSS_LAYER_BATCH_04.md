# Cross-layer coordinated upgrade — Batch 04

Date: 2026-12-25  
Branch: `agent/coordinated-batch-04`

## CI evidence carried forward

- Batch 02 commit `52d9d7e33471f06b9076dbe15c652355732dbc3f`: Python 3.11/3.12/3.13, dashboard build, persistent API/dashboard container build, Compose validation and container smoke test all passed (run 51690142838).
- Batch 03 commit `9734b2c0df7d91a366d8b64b275a1bafc7e96f88`: the same five CI jobs all passed (run 51690517916).
- Batch 04 has its own pending CI run; previous pass results do not imply Batch 04 passed.
- Termux/device acceptance remains NOT_RUN.

## 1. Sentiment source quality

Observed-at timestamps now require an explicit timezone. Survey fieldwork dates remain date-only ISO values. Boolean sample sizes and numeric values are rejected. Source coverage validates an integer staleness window and reads through the central Database read-only connection.

## 2. Industry/company metrics

Industry metrics now reject booleans and non-finite values in Porter force scores, market share, pricing proxy, capacity utilization, export share, input-cost ratio, HHI and peer comparisons. Numeric conversions are explicit and fail closed.

## 3. Event repository

Persisted event timestamps and reaction measurement times must include timezones and are normalized to UTC. Event payload JSON rejects NaN/Infinity. Event lookup and calendar reads use the read-only database gateway.

## 4. Report provenance

Every source record must be a mapping with non-empty source identifiers and references. Retrieved-at and data timestamps must be ISO-8601 with explicit timezone. Malformed source records are reported as validation issues instead of raising an incidental attribute error.

## 5. Reporting repository and scheduling

Report version lookup and due-schedule lookup use read-only queries. Report titles are required. Schedule timezone names are validated against the IANA database, and next-run / due / run timestamps require explicit timezone and are normalized to UTC. Schedule records do not imply that a scheduler worker is running.

## Regression coverage

- `tests/test_stage09_quality.py`
- `tests/test_stage11_industry.py`
- `tests/test_stage12_event_driven.py`
- `tests/test_stage19_reporting.py`

No migration was added or applied. No operational SQLite database was opened or modified. No market data was fabricated. No real-order functionality was added.
