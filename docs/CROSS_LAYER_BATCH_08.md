# Coordinated upgrade — Batch 08

Date: 2026-12-25  
Branch: `agent/coordinated-batch-08`  
Base: cumulative Batch 07 implementation.

Batch 08 connects fundamental-data quality and the technical indicator engine to a stricter, source-aware calculation boundary.

## 1. Fundamental numeric and ratio correctness

`src/fundamentals/analysis.py` rejects boolean values masquerading as numbers, rejects non-finite inputs, catches ratio overflow and prevents non-finite ratio outputs. Existing null-denominator behavior is preserved. No missing fundamental values are filled.

## 2. Peer comparability semantics

Peer comparisons continue to enforce currency, period end and frequency. When present on either record, unit, scale and adjustment status are also compared; mismatches exclude the peer from the comparable set and remain explicit in the result.

## 3. Fundamental metric provenance

`src/fundamentals/provenance.py` now validates finite JSON payloads, stable metric/formula identifiers, source document and row IDs, duplicate source identifiers, and deterministic SHA-256 lineage. Untraceable metrics remain labeled unverified rather than receiving fabricated lineage.

## 4. Indicator engine input contracts

`src/indicators/engine.py` rejects boolean numeric observations, string-as-sequence inputs, boolean periods, invalid MACD periods, non-finite/non-positive Bollinger multipliers, negative volume and inconsistent OHLC relationships.

## 5. Canonical OHLCV indicator adapter

`src/indicators/market_data_adapter.py` connects validated canonical bars to the existing SMA/EMA/RSI/MACD/ATR/Bollinger/OBV/ADL/Stochastic/ROC/support-resistance calculations. It returns a point-in-time snapshot with source IDs, instrument identity, price basis, timestamp and SHA-256 input hash. It emits no trading signal and has no order execution path.

## Regression tests

`tests/test_stage08_fundamental_indicator_integration.py` covers the new numeric, comparability, provenance and indicator integration contracts.

## Safety and acceptance

- No operational database was opened or modified.
- No migration was applied.
- No live data source was accessed; test fixtures are synthetic and explicitly labeled.
- No trading signal or order execution feature was added.
- Canonical 240-task master list remains unchanged.
- Termux/device acceptance remains `NOT_RUN`.
