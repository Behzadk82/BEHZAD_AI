# Coordinated Batch 19 — portfolio risk governance and stress testing

## Five implementation areas

1. **Covariance estimation** — aligned finite return series, sample covariance and explicit diagonal shrinkage; matrix symmetry and positive-semidefinite checks.
2. **Risk contribution analysis** — marginal/component risk, contribution shares and reconciliation to total portfolio volatility.
3. **Risk-budget allocation** — deterministic long-only allocation with user-supplied risk budgets, bounded-simplex weight constraints and convergence diagnostics.
4. **Portfolio constraint and stress engine** — maximum asset weight, group exposure caps and deterministic per-asset shock scenarios with P&L decomposition.
5. **Preview API/dashboard** — POST /portfolio/research-risk-preview combines covariance, risk budgets, contributions, constraints and stress scenarios in memory; Persian RTL panel.

## Main files

- src/portfolio/research_risk.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_portfolio_research_risk_batch19.py
- frontend/src/PortfolioResearchRiskPanel.tsx
- frontend/src/portfolio-research-risk.css
- frontend/src/main.tsx

## Safety

- Research estimates only; no order submission, brokerage connection or exchange connection.
- No real portfolio holdings are read and no recommendations are generated.
- No operational database or migration.
- Inputs are caller-supplied finite return series, weights and scenarios.
- Short selling is disabled; weights must be long-only and fully invested.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Live data, Termux/device and deployment: NOT_RUN.
- Canonical 240-task master list: unchanged.
- CI: pending exact Batch 19 PR head.
