# STAGE 02 — 02-A: Indicators Catalog

**Generated:** 2026-12-30T19:56:48+03:30
**Commit:** `a71460e`

## Files in src/indicators/

| File | LOC | Classes | Funcs |
|---|---:|---:|---:|
| `__init__.py` | 17 | 1 | 0 |
| `advanced.py` | 322 | 1 | 28 |
| `advanced_cli.py` | 18 | 0 | 1 |
| `advanced_service.py` | 246 | 1 | 2 |
| `cli.py` | 19 | 0 | 1 |
| `composite.py` | 297 | 0 | 25 |
| `cycles.py` | 251 | 1 | 16 |
| `engine.py` | 209 | 1 | 16 |
| `iran_market.py` | 96 | 1 | 6 |
| `market_calculation.py` | 319 | 1 | 13 |
| `market_data_adapter.py` | 88 | 0 | 1 |
| `momentum.py` | 501 | 1 | 32 |
| `mother_catalog.py` | 201 | 0 | 5 |
| `mother_engine.py` | 158 | 0 | 13 |
| `mother_execution.py` | 807 | 1 | 29 |
| `orderflow.py` | 268 | 1 | 24 |
| `price_structure.py` | 341 | 1 | 24 |
| `registry.py` | 121 | 0 | 1 |
| `service.py` | 18 | 1 | 0 |
| `stage02_batch1.py` | 135 | 1 | 9 |
| `stage02_iran_batch1.py` | 97 | 1 | 8 |
| `stage02_iran_batch2.py` | 87 | 1 | 8 |
| `stage02_iran_batch3.py` | 91 | 1 | 7 |
| `stage02_iran_batch4.py` | 112 | 1 | 7 |
| `stage02_iran_batch5.py` | 69 | 1 | 7 |
| `stage02_iran_batch5_code105.py` | 155 | 1 | 7 |
| `statistical.py` | 302 | 1 | 29 |
| `trend.py` | 504 | 1 | 32 |
| `volatility.py` | 360 | 1 | 23 |
| `volume.py` | 319 | 1 | 25 |

**Total LOC in src/indicators/: 6528**

## Catalog Files
- `src/ai_ecosystem/catalog.json` — 411 KB
- `src/ai_ecosystem/catalog.py` — 2 KB
- `src/behavioral_finance/master_catalog.py` — 1 KB
- `src/data/source_catalog.py` — 5 KB
- `src/fundamentals/catalog.py` — 1 KB
- `src/indicators/mother_catalog.py` — 12 KB
- `src/macro/catalog.py` — 6 KB
- `src/technical_analysis/catalog.py` — 5 KB

## Indicator catalog (if exists in ai_ecosystem)
- Keys: ['schema_version', 'stage', 'roadmap_items', 'categories', 'entries', 'installation_policy', 'runtime_profiles', 'roadmap_coverage']

## Registry (`src/indicators/registry.py`)
- LOC: **121**
- Dict entries (rough): **13**
- Distinct entries: **13**
- Sample: advanced_indicators, base_indicators, catalog_count, category, description, function_count, indicator_count, indicator_id, inputs, name, output_type, parameters, trading_signal

## Tests
- Test files: **16**
- Result: **154 passed**, 0 failed, 0 skipped

```
........................................................................ [ 93%]
..........                                                               [100%]
154 passed in 6.68s
```

**Status: 02-A ✅ DONE**