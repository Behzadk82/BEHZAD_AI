# Coordinated upgrade — Batch 07

Date: 2026-12-25  
Branch: `agent/coordinated-batch-07`  
Base: cumulative Batch 06 head `95c18c8c1cd1d59914f09b765bddc721b105a1ac`

This batch makes a functional end-to-end research path from canonical OHLCV bars to schema-checked model inference. It is not an audit-only change.

## 1. Causal market feature engineering

`src/ai_ecosystem/features/engineering.py` validates canonical bars, stable instrument identity, source provenance, explicit timezone, consistent price basis, positive OHLC prices, non-negative volume and strict chronological order. It builds trailing returns, SMA gaps, realized volatility, volume z-scores, intraday range and close-location features. Every feature at time t uses data no later than t.

## 2. Supervised dataset construction

`src/ai_ecosystem/datasets.py` creates forward-return labels for a caller-selected horizon. Future prices are used only for the target; they are not included in feature vectors. It preserves feature and target timestamps, source IDs, instrument identity, price basis, target alignment and deterministic dataset SHA-256.

## 3. Horizon-purged research training

`src/ai_ecosystem/research_pipeline.py` joins dataset construction with the existing chronological training workflow. The purge gap is automatically at least the target horizon, preventing train labels from overlapping the test period. Results include OOS metrics, model card, feature/target time ranges, dataset provenance and explicit research-only acceptance flags.

## 4. Model lifecycle registry

`src/ai_ecosystem/serving/registry.py` adds candidate registration and a controlled lifecycle. A candidate must include a valid model card and chronological OOS evaluation with a passing leakage guard. Promotion requires explicit operator approval. Registry remains process-local and non-persistent; no model is promoted automatically.

## 5. Schema-validated inference

`src/ai_ecosystem/serving/prediction.py` serves only explicitly approved research models, checks exact feature-name alignment, rejects boolean/non-finite values and returns a research-only prediction result. It has no order-submission interface.

## Regression tests

`tests/test_stage08_research_pipeline.py` covers feature engineering, source/time/OHLC validation, target horizon alignment, temporal purging, candidate lifecycle, approval gate and inference schema.

## Batch 06 regression repair

The latest Batch 06 CI run identified two issues in the new ML contract tests: string rows were converted into character lists before validation, and the expected non-finite error wording did not match the implementation. Batch 07 fixes both in runtime code; the corrected tests are included in the cumulative CI run.

## Safety and acceptance

- No operational SQLite database was opened or modified.
- No migration was applied.
- No external market source was accessed by this implementation.
- No real broker/exchange account, order submission, or trade execution capability was added.
- No model training on real market data or promotion has been performed; tests use synthetic fixtures only.
- Canonical 240-task master list remains unchanged.
- Termux/device acceptance remains `NOT_RUN`.
