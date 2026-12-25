# Coordinated upgrade — Batch 10

Date: 2026-12-25  
Branch: `agent/coordinated-batch-10`  
Base: cumulative Batch 09 implementation.

Batch 10 joins point-in-time fundamentals to market model datasets and adds model explainability to research output.

## 1. Hybrid market/fundamental dataset

`build_hybrid_market_fundamental_dataset` creates causal OHLCV features and, independently at every market feature timestamp, selects only financial records already published and received. Fundamental columns are restricted to the intersection available at every retained sample. No forward-fill, backfill, or imputation is performed. Target returns remain future-only labels.

## 2. Hybrid research training

`train_hybrid_market_fundamental_research` trains on the joined market/fundamental dataset using the existing chronological holdout. The purge gap is at least the forward target horizon. Model Card, OOS metrics, feature schema, source documents and point-in-time controls are returned.

## 3. Global model explainability

`src/ai_ecosystem/explainability.py` summarizes estimator global feature importance or mean absolute coefficients, normalizes weights, and computes an importance concentration statistic. It explicitly labels this as global association, not causal attribution.

## 4. Inference explainability

The approved-model prediction service now returns the model's global feature-importance summary alongside the prediction and exact feature schema. Models without supported importance metadata return an explicit unavailable status.

## 5. Research report integration

The integrated report builder accepts an optional model-explainability section. It rejects interpretations that omit the non-causal limitation and preserves missing/inconsistent components.

## Regression tests

`tests/test_stage08_hybrid_research.py` covers time-varying restatement availability, hybrid dataset assembly, horizon-purged training, feature importance normalization, and explainability inclusion in the integrated report.

## Safety and acceptance

- No operational database was opened or modified.
- No migration was applied.
- No live data source was accessed; tests use synthetic fixtures.
- Fundamental values are selected point-in-time; no missing feature is imputed or backfilled.
- Feature importance is not represented as causal explanation.
- No order execution or investment recommendation is generated.
- Canonical 240-task master list remains unchanged.
- Termux/device acceptance remains `NOT_RUN`.
