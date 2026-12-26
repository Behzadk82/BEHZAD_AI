# Cross-layer coordinated upgrade — Batch 05

Date: 2026-12-25  
Branch: `agent/coordinated-batch-05-integrated`  
Base: corrected Batch 04 head `4f381c46bafa63b84d4807dbf147185b1a910ffd`

Batch 05 advances five related analytical and market-data areas in one cumulative branch.

## 1. AI/ML evaluation metrics

Regression metrics reject booleans, non-numeric and non-finite inputs, require aligned non-empty series, and define null MAPE when all actual values are zero and null R² when target variance is zero. Classification metrics validate aligned labels and compute accuracy, precision, recall and F1.

## 2. Drift diagnostics

Feature drift uses population stability index (PSI) and standardized mean shift. Samples must contain sufficient finite observations; bins and thresholds are validated; the critical threshold cannot be below the warning threshold.

## 3. Model health monitoring

Monitoring distinguishes an evaluated healthy state from missing operational metrics. If an error-rate limit exists but no observed error rate is available, status is `awaiting_metrics`, not `healthy`. Error-rate and latency inputs must be finite and bounded. Alert delivery remains explicitly unconfigured.

## 4. Market microstructure validation

Order-book prices/sizes, trade quantities, imbalance inputs and execution quantities reject booleans and non-finite values. Duration-weighted TWAP requires timezone-aware timestamps, unique observations, and complete coverage of the requested window. It does not infer order-book depth from OHLCV data.

## 5. Market-intelligence service and history

Persisted timestamps are normalized to UTC, history uses the read-only database gateway, and limits are strictly bounded integers. Trade prices and quantities reject boolean values.

## Regression tests

- `tests/test_stage08_unified.py`
- `tests/test_stage10_microstructure.py`

## Integrated repair from Batch 04

The earlier Batch 04 CI run identified nine failures: three industry checks caused by a missing `math.` namespace, and six Stage 09 tests whose date-only `observed_at` fixtures contradicted the timezone-aware contract. The integrated branch fixes the namespace and updates fixtures to explicit UTC offsets. The validation contract is not weakened.

## Safety and acceptance

- CI for this integrated head is the acceptance gate; no PASS is claimed until it completes.
- No operational SQLite database was opened or modified.
- Migration 0034 remains committed but NOT applied.
- No market source was accessed; order-book feed acceptance remains pending authorized provider evidence.
- No raw data was moved or deleted.
- Canonical 240-task master list unchanged.
- No real-order submission or brokerage/exchange account connection added.
- Termux/device acceptance remains NOT_RUN.
