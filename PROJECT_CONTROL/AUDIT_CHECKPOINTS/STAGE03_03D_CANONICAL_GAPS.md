# STAGE 03 — 03-D: Canonical Gaps (Missing from 280)

**Date:** 2026-12-30T23:23:08+03:30

## 156 کانونیکال بدون پیاده‌سازی

| ID | Slug | Name | Subsystem | Data req |
|---:|---|---|---|---|
| 16 | `behzad_016` | ADXR - Average Directional Movement Rating | trend_momentum | `OHLCV_daily` |
| 20 | `behzad_020` | Ichimoku Kinko Hyo | trend_momentum | `OHLCV_daily` |
| 21 | `behzad_021` | Aroon Indicator | trend_momentum | `OHLCV_daily` |
| 22 | `behzad_022` | Aroon Oscillator | trend_momentum | `OHLCV_daily` |
| 23 | `behzad_023` | Vortex Indicator | trend_momentum | `OHLCV_daily` |
| 26 | `behzad_026` | Gator Oscillator | trend_momentum | `OHLCV_daily` |
| 28 | `behzad_028` | Guppy Multiple Moving Average (GMMA) | trend_momentum | `OHLCV_daily` |
| 31 | `behzad_031` | Trend Intensity Index | trend_momentum | `OHLCV_daily` |
| 32 | `behzad_032` | Chande Trend Meter | trend_momentum | `OHLCV_daily` |
| 37 | `behzad_037` | Stochastic Oscillator | trend_momentum | `OHLCV_daily` |
| 52 | `behzad_052` | Inverse Fisher Transform | trend_momentum | `OHLCV_daily` |
| 56 | `behzad_056` | Relative Momentum | trend_momentum | `OHLCV_daily` |
| 59 | `behzad_059` | Elder Force Index | trend_momentum | `OHLCV_daily` |
| 60 | `behzad_060` | Bull Bear Power | trend_momentum | `OHLCV_daily` |
| 61 | `behzad_061` | Psychological Line (PSY) | trend_momentum | `OHLCV_daily` |
| 62 | `behzad_062` | SMI - Stochastic Momentum Index | trend_momentum | `OHLCV_daily` |
| 63 | `behzad_063` | KDJ Indicator | trend_momentum | `OHLCV_daily` |
| 64 | `behzad_064` | DMI Oscillator | trend_momentum | `OHLCV_daily` |
| 67 | `behzad_067` | Volume EMA | volume_money_flow | `OHLCV_daily` |
| 69 | `behzad_069` | Accumulation/Distribution Line (A/D) | volume_money_flow | `OHLCV_daily` |
| 70 | `behzad_070` | Chaikin Money Flow (CMF) | volume_money_flow | `OHLCV_daily` |
| 72 | `behzad_072` | MFI - Money Flow Index | volume_money_flow | `OHLCV_daily` |
| 75 | `behzad_075` | Volume Price Trend (VPT) | volume_money_flow | `OHLCV_daily` |
| 79 | `behzad_079` | Volume Oscillator | volume_money_flow | `OHLCV_daily` |
| 81 | `behzad_081` | Price Volume Rank | volume_money_flow | `OHLCV_daily` |
| 87 | `behzad_087` | Money Flow Volume | volume_money_flow | `OHLCV_daily` |
| 88 | `behzad_088` | Demand Index | volume_money_flow | `OHLCV_daily` |
| 90 | `behzad_090` | Volume Weighted MACD | volume_money_flow | `OHLCV_daily` |
| 96 | `behzad_096` | Keltner Channels | trend_momentum | `OHLCV_daily` |
| 97 | `behzad_097` | Donchian Channels | trend_momentum | `OHLCV_daily` |
| 98 | `behzad_098` | Standard Deviation | trend_momentum | `OHLCV_daily` |
| 106 | `behzad_106` | Moving Average Envelopes | trend_momentum | `OHLCV_daily` |
| 107 | `behzad_107` | Projection Bands | trend_momentum | `OHLCV_daily` |
| 108 | `behzad_108` | Fractal Chaos Bands | trend_momentum | `OHLCV_daily` |
| 110 | `behzad_110` | Relative Volatility Index (RVI) | trend_momentum | `OHLCV_daily` |
| 111 | `behzad_111` | Pivot Points Classic | price | `OHLCV_daily` |
| 119 | `behzad_119` | Fibonacci Arcs | price | `OHLCV_daily` |
| 123 | `behzad_123` | Donchian Support/Resistance | price | `OHLCV_daily` |
| 125 | `behzad_125` | Dynamic Support and Resistance | price | `OHLCV_daily` |
| 126 | `behzad_126` | Floor Trader Pivots | price | `OHLCV_daily` |
| 127 | `behzad_127` | CPR - Central Pivot Range | price | `OHLCV_daily` |
| 129 | `behzad_129` | Previous High/Low Levels | price | `OHLCV_daily` |
| 130 | `behzad_130` | Weekly and Monthly Pivot Levels | price | `OHLCV_daily` |
| 131 | `behzad_131` | Smart Money Flow | volume_money_flow | `OHLCV_daily` |
| 134 | `behzad_134` | Accumulation/Distribution | volume_money_flow | `OHLCV_daily` |
| 135 | `behzad_135` | OBV Divergence | volume_money_flow | `OHLCV_daily` |
| 138 | `behzad_138` | Buying Pressure | volume_money_flow | `OHLCV_daily` |
| 139 | `behzad_139` | Selling Pressure | volume_money_flow | `OHLCV_daily` |
| 142 | `behzad_142` | Money Flow Oscillator | volume_money_flow | `OHLCV_daily` |
| 143 | `behzad_143` | Volume Imbalance | volume_money_flow | `tick_or_orderbook` |
| ... | | (106 more) | | |

## By data_requirement

| Requirement | Count | Action |
|---|---:|---|
| `OHLCV_daily` | 69 | 🔧 implementable from OHLCV |
| `OHLCV_daily + iran_market_fields` | 45 | 🔧 implementable from OHLCV |
| `composite_multi_source` | 19 | 🔧 depends on other indicators |
| `full_market_coverage` | 18 | 🔧 implementable from OHLCV |
| `tick_or_orderbook` | 3 | ⏸ awaiting source |
| `OHLCV_intraday` | 2 | ⏸ awaiting intraday |

**Status: 03-D ✅ DONE**