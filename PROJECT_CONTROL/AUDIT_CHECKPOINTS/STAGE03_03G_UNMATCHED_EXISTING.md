# STAGE 03 — 03-G: Unmatched Existing Analysis

**Total unmatched existing:** 150

## Categories

| Category | Count | Note |
|---|---:|---|
| Helper functions (prefix) | 4 | internal — exclude from canonical mapping |
| Indicator candidates | 146 | need review — could be new indicators |

## File distribution

| File | Count |
|---|---:|
| `src/technical_analysis/engine.py` | 25 |
| `src/indicators/orderflow.py` | 19 |
| `src/indicators/composite.py` | 18 |
| `src/indicators/advanced.py` | 9 |
| `src/indicators/cycles.py` | 9 |
| `src/indicators/stage02_iran_batch3.py` | 5 |
| `src/indicators/price_structure.py` | 5 |
| `src/indicators/stage02_iran_batch1.py` | 5 |
| `src/indicators/trend.py` | 5 |
| `src/indicators/statistical.py` | 5 |
| `src/indicators/stage02_iran_batch5.py` | 5 |
| `src/indicators/stage02_iran_batch4.py` | 4 |
| `src/indicators/volatility.py` | 4 |
| `src/indicators/advanced_service.py` | 3 |
| `src/technical_analysis/service.py` | 3 |

## Sample helpers (15)

- `build_mapped_catalog`
- `validate_ohlcv`
- `validate_provenance`
- `validate_registry`

## Sample indicator candidates (30)

- `AdvancedIndicatorService.calculate`
- `AdvancedIndicatorService.initialize`
- `AdvancedIndicatorService.register_catalog`
- `IndicatorEngine.calculate`
- `IndicatorService.catalog`
- `TechnicalAnalysisService.analyze`
- `TechnicalAnalysisService.history`
- `TechnicalAnalysisService.initialize`
- `absorption_detection`
- `acceptance_catalog`
- `active_buyer_code_count`
- `active_seller_code_count`
- `adl`
- `alphatrend`
- `analyze_price_action`
- `andrews_pitchfork`
- `andrews_pitchfork_analysis`
- `aroon`
- `atr_trailing_stop`
- `attach_output_lineage`
- `automatic_trendlines`
- `bid_ask_imbalance`
- `block_trade_value`
- `breakout_analysis`
- `buyer_seller_count_ratio`
- `calculate`
- `calculate_for_instrument`
- `calculate_indicator`
- `calculate_market_indicator_snapshot`
- `calendar_seasonality`

**Status: 03-G ✅ DONE**