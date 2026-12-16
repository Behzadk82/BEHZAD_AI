# Stage 05 — Valuation

- Package: `PACKAGE_05_VALUATION`
- Scope: master missing-items 47–50.
- Local implementation: source-linked automatic valuation-input resolution; explicit source document/row/URI lineage; defensible peer-set construction with duplicate, industry, currency, period, frequency, valuation-basis and lineage filters; FCFF/WACC and FCFE/cost-of-equity controls; period/unit/currency and discount-rate/terminal-growth validation; cross-method dispersion diagnostics.
- Existing valuation methods in `src/valuation/engine.py` are preserved; this package adds integration controls and tests without replacing the engine.
- No database migration. Central SQLite schema remains unchanged.
- External market prices, real financial source records and a verified peer universe are not fabricated. Those acceptance items remain `Awaiting_source` until source connection and ingestion.
- Local acceptance requires the Termux installer and complete repository test suite to pass.
