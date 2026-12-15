# Stage 03 — Technical Analysis Capability Catalog

The complete executable catalog is in `src/technical_analysis/catalog.py`. Each output capability has a stable, independent `P03-CAP-*` ID, declared inputs, an output key, a limitation and an independent acceptance-test reference. Similar methods may share calculation primitives without merging their capability IDs.

| Domain | Included capabilities |
|---|---|
| Trend / structure | Trend horizons, swing pivots, HH/HL/LH/LL/EH/EL, BOS/CHoCH, multi-timeframe analysis |
| Price action | Candle geometry, chart patterns, support/resistance, gaps, breakout, false breakout, pullback |
| Geometry | Fibonacci retracement, Gann angle geometry, Andrews Pitchfork, price channels |
| Pattern analysis | Elliott Wave impulse candidates, Harmonic pattern ratio candidates |
| Liquidity | Supply/demand zones, FVG, liquidity pools, order-block candidates |
| Volume / momentum context | VPA, divergence, convergence, price cycles |
| Evidence / integration | Technical execution checklist, output lineage, source provenance, persistent analysis history |

## Mandatory provenance for service outputs

Every `TechnicalAnalysisService.analyze` call requires a data ID, source ID, timezone-aware source timestamp, input-period start/end and an explicit source status. The service hashes the raw OHLCV input and each individual output. Source lineage is stored in the same central `technical_analysis_runs.result_json` record.

## Acceptance requirements

| ID | Requirement | Current package status |
|---|---|---|
| P03-034 | Trace all outputs to data ID, source ID, timestamp and input period | Implemented; unit-tested |
| P03-035 | Elliott Wave on labeled fixture | Controlled fixture tested; real data pending |
| P03-036 | Harmonic Patterns on labeled fixture | Controlled fixture tested; real data pending |
| P03-037 | Gann Analysis on labeled fixture | Controlled fixture tested; real data pending |
| P03-038 | Andrews Pitchfork on labeled fixture | Controlled fixture tested; real data pending |
| P03-039 | Independent capability IDs and acceptance references | Implemented; unit-tested |
| P03-040 | Operational evaluation against real data persisted in central DB | Awaiting source connection |

The labeled fixture is explicitly synthetic test material, not a real market dataset. Live-source validation is deferred until the project's final data-connection pass. This does not block offline package construction, but Stage 03 must remain `In_progress` until P03-040 is accepted.

All analysis is descriptive. Heuristic pattern candidates are not confirmations, forecasts or trading signals.
