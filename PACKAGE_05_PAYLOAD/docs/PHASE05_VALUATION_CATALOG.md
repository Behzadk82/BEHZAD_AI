# Phase 05 — Valuation catalog and acceptance

## Master scope

| Missing item | Capability | Local acceptance evidence | External evidence still required |
|---|---|---|---|
| 47 | Automatically resolve valuation inputs from financial statements and sourced prices | Explicit field mapping, source document/row/URI lineage, consistent currency/unit/as-of-date checks | Actual statement rows and market-price provider records |
| 48 | Defensible real peer set | Industry, currency, period-end proximity, frequency, valuation-basis, duplicate, target-company and lineage filters; median benchmark | Real peer universe and verified industry classifications |
| 49 | Unit, currency, period, discount rate and cash-flow basis controls | FCFF/WACC and FCFE/cost-of-equity pairing; ISO dates; frequency; terminal growth below discount rate | Validated real-world model inputs and currency/unit conversion policy where needed |
| 50 | Independent validation of valuation methods | Cross-method comparison with common currency/unit, dispersion and review threshold | Independently sourced real-company cases and analyst-reviewed expected ranges |

## Interfaces

- `assemble_valuation_inputs(financial_records, market_records, field_map)` returns resolved model inputs with lineage.
- `select_peer_set(target, candidates, metric=..., max_period_days=120, min_peers=2)` returns accepted/excluded peers and median multiple.
- `validate_valuation_context(model, context)` validates model basis and context.
- `compare_valuation_methods(results, tolerance_pct=25.0)` reports method dispersion without declaring any method ground truth.

## Evidence policy

Every source-dependent value must include source document ID, source row ID and source URI. Missing data remains unavailable; no prices, peers, forecasts or source records are synthesized. A passing local test suite proves implementation behavior against controlled fixtures only, not live-source acceptance.
