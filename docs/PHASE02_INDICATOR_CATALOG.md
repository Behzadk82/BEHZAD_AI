# BEHZAD_AI — Phase 02 / ZIP 01 Indicator Catalog

## Scope
This package implements subgroups 2.1–2.5 from the master roadmap: trend, momentum, volatility, volume, and rolling support/resistance. It is an indicator calculation layer only. It does not issue buy/sell/hold signals, predictions, or investment recommendations.

## Stable identifiers
| ID | Category | Inputs | Parameters | Output |
|---|---|---|---|---|
| IND-SMA | Trend | close | period | SMA series |
| IND-EMA | Trend | close | period | EMA series |
| IND-WMA | Trend | close | period | WMA series |
| IND-MACD | Momentum | close | fast, slow, signal | MACD, signal, histogram |
| IND-RSI | Momentum | close | period | RSI series |
| IND-STOCHASTIC | Momentum | high, low, close | k_period, d_period | %K, %D |
| IND-ROC | Momentum | close | period | ROC percent |
| IND-ATR | Volatility | high, low, close | period | ATR |
| IND-BOLLINGER | Volatility | close | period, multiplier | middle, upper, lower, width |
| IND-OBV | Volume | close, volume | none | OBV |
| IND-ADL | Volume | high, low, close, volume | none | ADL |
| IND-SUPPORT_RESISTANCE | Price Structure | high, low | window | rolling support/resistance |

## Calculation conventions
- SMA: arithmetic mean over a complete trailing window.
- EMA: seed with SMA of the first complete period; alpha = 2/(period+1).
- WMA: linear weights 1..period, newest value receives highest weight.
- RSI: Wilder smoothed average gains/losses; all-up = 100, flat = 50.
- MACD: EMA(fast) − EMA(slow); signal is EMA of MACD; histogram = MACD − signal.
- Stochastic: 100 × (close − rolling low)/(rolling high − rolling low); flat range = 50.
- ROC: 100 × (current/prior − 1); zero denominator yields null.
- True Range: max(high-low, abs(high-prev_close), abs(low-prev_close)); ATR uses Wilder smoothing after initial simple mean.
- Bollinger: population standard deviation; upper/lower = SMA ± multiplier × stddev; width = (upper-lower)/abs(SMA).
- OBV: cumulative volume added/removed by close direction; first valid point is zero.
- ADL: cumulative money-flow multiplier × volume; high=low produces zero multiplier.
- Support/resistance: extrema of the prior `window` completed bars, excluding current bar.

## Data quality and warm-up
- Output series preserve source length and use JSON null before warm-up or wherever a required input is missing.
- Periods must be positive integers; MACD fast must be less than slow; multiplier must be positive.
- Non-finite values, negative volume and mismatched OHLCV lengths are rejected.
- No forward fill, interpolation, or synthetic price generation is performed.
- OHLC input checks reject high < low and negative close; upstream source/unit validation remains the data layer's responsibility.
- All formulas are deterministic and unit-tested against explicit numerical fixtures; no external indicator package is required.

## Persistence and integration
- Additive migration `0003_indicators.sql` creates definition and result tables in the existing central database.
- Results are keyed by indicator ID, instrument, timeframe, point index and parameter JSON.
- Persistence requires an existing instrument identity in the central `instruments` table.
- Uses the existing `Database` gateway and `load_settings()` from the core. No second core, configuration or SQLite file is created.

## CLI
```bash
python -m src.indicators.cli init
python -m src.indicators.cli catalog
python -m src.indicators.cli calculate SMA --input-json '{"values":[10,11,12,13]}' --params-json '{"period":3}' --no-persist
python -m src.indicators.cli calculate RSI --input-json '{"close":[10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25]}' --params-json '{"period":14}' --no-persist
```

## Known boundaries
- This ZIP covers only 2.1–2.5. Order-flow/liquidity, statistical/mathematical, cycle/time, advanced/composite and Iran-specific tools belong to Phase 02 ZIP 02.
- This ZIP does not repair or suppress the `missing_identity` errors observed in Phase 01. Those errors mean source rows were received without the required stable instrument code and symbol. No instrument or observation should be fabricated to make indicator calculations possible.
- Live market-data validation is not claimed. Termux installation and the user's actual market data remain pending until tested on device.
