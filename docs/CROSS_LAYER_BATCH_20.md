# Coordinated Batch 20 — research strategy signal pipeline

## Five implementation areas

1. **Strategy signal contract** — stable instrument, strategy/model identity, model version, dataset hash, feature-schema hash, confidence and timezone-aware generated/available timestamps.
2. **Hysteresis strategy rules** — long/flat state transitions with separate entry/exit thresholds, maximum active positions, per-asset cap and explicit residual cash weight.
3. **Backtest adapter** — strictly chronological target weights converted to the existing next-bar-open backtest signal contract; cash instrument must be present and weights must sum to one.
4. **Strategy/model attribution** — period P&L contributions use only the most recent signal snapshot available before each return timestamp; strict time alignment and model/strategy lineage.
5. **Preview API/dashboard** — POST /strategy/research-preview creates weights, backtest adapter inputs and optional attribution in memory; Persian RTL panel.

## Main files

- src/strategy/contracts.py
- src/strategy/rules.py
- src/strategy/adapter.py
- src/strategy/attribution.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_strategy_pipeline_batch20.py
- frontend/src/StrategyResearchPanel.tsx
- frontend/src/strategy-research.css
- frontend/src/main.tsx

## Safety

- Long-only; no leverage, shorting, brokerage or exchange connection.
- Cash weight is explicit; no hidden normalization or missing cash.
- Model/data lineage and availability timestamps are required.
- Future signals are excluded; adapter outputs next-bar-open execution only.
- Preview API is in-memory; no database persistence.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Live data, Termux/device and deployment: NOT_RUN.
- Canonical 240-task master list: unchanged.
- CI: pending exact Batch 20 PR head.
