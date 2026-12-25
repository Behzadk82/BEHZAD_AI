# Coordinated Batch 18 — research backtesting and explicit corporate-action handling

## Five implementation areas

1. **Next-bar research backtest engine** — aligned instrument bars, stable identities, explicit raw/adjusted price basis, signals generated at bar t and executed only at the next bar open; last-bar signals without a complete return interval are rejected.
2. **Explicit transaction-cost model** — fee, slippage and market-impact basis points are supplied by the researcher; turnover and cost are separately reported; no broker or exchange connection.
3. **Corporate-action price adjustment** — only explicit action factors with action IDs, source references, availability timestamps, complete-coverage confirmation and a declared factor convention are applied. Volume adjustment is explicitly not performed.
4. **Risk/performance report** — NAV curve, total and annualized return, volatility, drawdown, costs, trade count, risk engine metrics and aligned benchmark active returns.
5. **Preview API/dashboard** — POST /backtest/research-preview executes in memory and returns simulation/report; Persian RTL panel shows equity curve and assumptions.

## Main files

- src/backtesting/engine.py
- src/backtesting/execution_model.py
- src/backtesting/corporate_actions.py
- src/backtesting/report.py
- src/backtesting/__init__.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_research_backtesting_batch18.py
- frontend/src/ResearchBacktestPanel.tsx
- frontend/src/research-backtest.css
- frontend/src/main.tsx

## Safety

- Simulation only: no order submission, brokerage connection or exchange connection.
- No live data retrieval or database persistence.
- Signals are executed on the next bar open; same-bar lookahead is rejected.
- Short selling and leverage are disabled.
- Corporate-action factors and coverage must be explicitly supplied; no missing action data is inferred.
- Volume adjustment is not performed.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Termux/device and deployment: NOT_RUN.
- Canonical 240-task master list: unchanged.
- CI: pending exact Batch 18 PR head.
