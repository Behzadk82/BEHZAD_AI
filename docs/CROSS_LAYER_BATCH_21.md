# Coordinated Batch 21 — virtual paper portfolio and simulated fills

## Five implementation areas

1. **Virtual portfolio ledger** — process-local cash/positions, simulated fill events, idempotency payload hashes and append-only SHA-256 hash chain.
2. **Next-bar fill simulator** — caller-supplied signal and next-bar execution timestamps, prices, fee and slippage; sell-first/buy-second preflight; no state writes if risk/cash gates fail.
3. **Risk limits** — maximum asset weight, minimum cash reserve, maximum turnover, long-only weights and post-cost risk validation.
4. **Ledger reconciliation** — independent event replay, cash/position comparison and hash-chain verification.
5. **Preview API/dashboard** — POST /paper-trading/virtual-simulation creates an ephemeral ledger, simulates a rebalance and returns fill/reconciliation details; Persian RTL panel.

## Main files

- src/paper_trading/ledger.py
- src/paper_trading/fill_simulator.py
- src/paper_trading/risk_limits.py
- src/paper_trading/reconciliation.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_virtual_paper_trading_batch21.py
- frontend/src/VirtualPaperTradingPanel.tsx
- frontend/src/virtual-paper-trading.css
- frontend/src/main.tsx

## Safety

- This is virtual paper simulation only; no external account, broker or exchange connection.
- No real orders or exchange messages are created or sent.
- Ledger is process-local and NOT durable; API request state is ephemeral.
- Cash, turnover, position caps and post-cost cash reserve are checked before any virtual ledger writes.
- Idempotency keys cannot be reused with a different fill payload.
- Hash-chain integrity and event replay are checked.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Live data, Termux/device and deployment: NOT_RUN.
- Canonical 240-task master list: unchanged.
- CI: pending exact Batch 21 PR head.
