# Stage 11 — Industry and Company Analysis

## Scope
1. Industry lifecycle classification (emerging, growth, mature, declining, unknown).
2. Porter's Five Forces with five independent 1–5 scores and explicit coverage.
3. Value-chain mapping; SWOT; PESTEL.
4. Market-share, pricing-power descriptive proxy, capacity utilization, export share, input-cost ratio.
5. Industry concentration HHI; peer comparison; stakeholder map; development pipeline.
6. Evidence-aware company/industry observations, ratio calculations, peer mean/median/range/coverage, and reproducible analysis runs.
7. Central SQLite persistence with source IDs, evidence references, period, units, currency, frequency, quality status, hashes, deduplication, and backup/migration handling.

## Data contract
Each persisted observation requires entity ID/type, period, source ID, non-empty metrics, and at least one evidence record. Evidence requires source ID/name, reference, and timezone-aware observation timestamp. Unsupported metric names, non-finite values, and negative metric values are rejected. Ratios with missing or zero denominators are returned as null, not imputed.

## Methodological limits
- Porter, SWOT, PESTEL, lifecycle and stakeholder outputs are structured analyst judgments, not objective measurements. Store their evidence and method.
- `pricing_power` is a descriptive ratio proxy, not a causal price elasticity estimate.
- Market share and peer analysis are only comparable when market definition, period, currency, consolidation scope and units align. The package preserves metadata but does not infer equivalence.
- HHI fractional input expects shares that are normalized internally; `concentration_hhi_percent` expects percentage shares totaling at most 100 and returns the 0–10,000 scale.
- Peer summaries do not impute missing observations. Sample count and coverage are explicit.
- A source reference is provenance, not proof of truth. Live-source acceptance remains pending until connected source records are reconciled against authoritative disclosures.

## Acceptance
Installer must back up the central database and overwritten files, apply additive migration 0020, pass Stage 11 and Stage 10 persistence/regression tests, and pass SQLite health checks. This package does not claim live-source acceptance.
