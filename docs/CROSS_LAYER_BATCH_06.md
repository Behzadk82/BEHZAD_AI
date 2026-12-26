# Cross-layer coordinated upgrade — Batch 06

Date: 2026-12-25  
Branch: `agent/coordinated-batch-06`  
Base: integrated five-batch head `e9db3334d3ce882a3c03763e7bbd318aad5c4997`

Batch 06 hardens five AI/ML contracts without training a model or accessing live market data.

## 1. Feature screening

Feature matrices are normalized to finite numeric rectangular rows. Boolean, non-numeric and non-finite values are rejected. Variance and correlation thresholds are validated before screening. No missing-value imputation is introduced.

## 2. Feature importance

Feature importances and coefficients must be finite numeric values. Boolean coefficients are rejected, importance values must be non-negative, and feature names must be non-empty, unique and aligned with the importance vector. Linear coefficients are converted to mean absolute importance only after numeric validation.

## 3. Dataset fingerprint

Dataset fingerprints are deterministic SHA-256 digests over a canonical JSON representation. The feature matrix must be finite, numeric, rectangular and row-aligned with labels. Unsupported objects are not converted with `default=str`; NaN and infinity are rejected. Mapping key order does not change the digest.

## 4. Model card

Model cards require a valid model name/version, a supported task, non-empty unique feature names, mapping-shaped parameters/environment, finite JSON metadata, a 64-character SHA-256 dataset hash and a valid optional random seed/code version. No model promotion is implied.

## 5. Regime diagnostics

The transparent rolling regime classifier validates window and history parameters, finite numeric returns, non-negative trend thresholds and finite non-negative volatility thresholds. It remains a descriptive rule-based diagnostic, not a forecast or investment recommendation.

## Regression tests

- `tests/test_stage08_ml_contracts.py`

Coverage includes boolean/non-finite values, malformed thresholds, coefficient/importance validation, deterministic fingerprints, model-card metadata and regime classifier input contracts.

## Safety and acceptance

- CI for this branch must pass before merge.
- No operational SQLite database was opened or modified.
- No live data source was accessed.
- No model was trained, promoted or connected to an execution service.
- No raw data was moved or deleted.
- Canonical 240-task master list unchanged.
- Termux/device acceptance remains NOT_RUN.
