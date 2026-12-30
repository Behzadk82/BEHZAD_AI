# STAGE 03 — 03-F: Orphan Resolution

**Total orphans still unmatched:** 100

## By file

| File | Count |
|---|---:|
| `src/indicators/orderflow.py` | 18 |
| `src/indicators/composite.py` | 18 |
| `src/indicators/advanced.py` | 9 |
| `src/indicators/cycles.py` | 9 |
| `src/indicators/stage02_iran_batch3.py` | 5 |
| `src/indicators/stage02_iran_batch1.py` | 5 |
| `src/indicators/trend.py` | 5 |
| `src/indicators/statistical.py` | 5 |
| `src/indicators/stage02_iran_batch5.py` | 5 |
| `src/indicators/price_structure.py` | 4 |
| `src/indicators/stage02_iran_batch4.py` | 4 |
| `src/indicators/volatility.py` | 4 |
| `src/indicators/volume.py` | 2 |
| `src/indicators/stage02_iran_batch2.py` | 2 |
| `src/indicators/market_data_adapter.py` | 1 |

## By category

| Category | Count | Interpretation |
|---|---:|---|
| mother_dynamic | 0 | probably wired dynamically via mother_catalog/mother_engine |
| registry_direct | 0 | in registry files (text mismatch, likely wired) |
| indicators_standalone | 100 | standalone in src/indicators/ — need wiring |
| technical_analysis | 0 | in TA module |
| other | 0 | needs review |

## Sample (10 from each category)

### indicators_standalone
- `absorption_detection`
- `active_buyer_code_count`
- `active_seller_code_count`
- `alphatrend`
- `aroon`
- `atr_trailing_stop`
- `automatic_trendlines`
- `bid_ask_imbalance`
- `block_trade_value`
- `buyer_seller_count_ratio`

**Status: 03-F ✅ DONE**