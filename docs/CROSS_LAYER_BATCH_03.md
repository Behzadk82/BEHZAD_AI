# Cross-layer coordinated upgrade — Batch 03

Date: 2026-12-25  
Branch: `agent/coordinated-batch-03`

This batch advances five connected analytical layers while preserving the existing architecture and canonical task list.

## 1. Fundamental period and publication-time semantics

Financial period dates now require exact ISO calendar-date format. Publication and receipt timestamps, when supplied, must include explicit timezones and are compared as UTC instants. This avoids incorrect ordering caused by lexicographic comparison of timestamps with different offsets. Early receipt remains possible only with an explicit explanation.

## 2. Bounded financial statement extraction

The extraction adapter now exposes configurable bounds for source file bytes, XLSX uncompressed archive bytes, extracted rows and PDF pages. CSV row iteration stops at the limit; JSON row count is checked; XLSX archive expansion is checked before XML reads; invalid shared-string references are rejected. Scanned PDFs and unsupported dependencies retain explicit awaiting states rather than false success.

## 3. Valuation peer-set validation

Peer selection now validates metric names, maximum period distance and minimum peer count. Invalid, missing, non-finite or non-positive peer multiples are excluded with the reason `invalid_metric` instead of aborting the entire peer-set operation. Existing context matching and source-lineage requirements remain in force.

## 4. Risk calculation and repository controls

Risk inputs reject booleans, non-finite values and invalid negative exposures. Evidence references must be non-empty strings. JSON persistence disallows NaN/Infinity. Risk history reads use the central Database read-only gateway. This remains risk measurement and research support, not order execution.

## 5. Portfolio analytics

CAPM, tracking error, factor regressions, active share and factor-style allocation now validate finite numeric observations, aligned series, positive annualization factors and long-only simplex weights. Booleans and negative weights are rejected. Iterable return inputs remain supported.

## Regression coverage and gates

Tests were extended in:
- `tests/test_package04_fundamentals.py`
- `tests/test_package05_valuation_integration.py`
- `tests/test_stage13_risk_operational.py`
- `tests/test_stage14_portfolio.py`

No migration was added or applied. No operational SQLite database was opened or modified. No market data was fabricated. No real order submission was introduced. CI and device acceptance remain pending.
