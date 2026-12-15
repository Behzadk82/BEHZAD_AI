# Phase 02 ZIP 02 — Catalog and conventions

| ID | Group | Function | Inputs | Parameters |
|---|---|---|---|---|
| IND-VWAP | volume | Cumulative typical-price volume weighted average | high,low,close,volume | none |
| IND-ROLLING_VWAP | volume | Rolling volume weighted average | high,low,close,volume | period |
| IND-MFI | volume | Money Flow Index | high,low,close,volume | period |
| IND-CMF | volume | Chaikin Money Flow | high,low,close,volume | period |
| IND-ZSCORE | statistical | Rolling population z-score | values | period |
| IND-ROLLING_STD | statistical | Rolling population standard deviation | values | period |
| IND-ROLLING_VARIANCE | statistical | Rolling population variance | values | period |
| IND-ROLLING_CORRELATION | statistical | Rolling Pearson correlation | x,y | period |
| IND-ROLLING_BETA | statistical | Rolling beta of simple returns | asset,benchmark | period |
| IND-AUTOCORRELATION | statistical | Rolling lag autocorrelation | values | lag,period |
| IND-DOMINANT_CYCLE | cycles | Lag with strongest positive rolling autocorrelation | values | min_lag,max_lag,period |
| IND-ADX | composite | Average Directional Index and directional components | high,low,close | period |
| IND-AROON | composite | Aroon up/down and oscillator | high,low | period |
| IND-DONCHIAN | composite | Donchian channel | high,low | period |
| IND-ICHIMOKU | composite | Ichimoku lines; spans returned unshifted | high,low | conversion,base,span_b,displacement |
| IND-KELTNER | composite | Keltner channel from supplied EMA and ATR | high,low,close,ema_values,atr_values | multiplier |
| IND-PRICE_LIMIT_POSITION | iran_market | Close position within supplied daily price limits | close,lower_limit,upper_limit | none |
| IND-ORDER_BOOK_IMBALANCE | iran_market | Bid/ask displayed queue volume imbalance | buy_volume,sell_volume | none |
| IND-RETAIL_FLOW_IMBALANCE | iran_market | Retail versus institutional net-volume imbalance | retail_buy_volume,retail_sell_volume,institutional_buy_volume,institutional_sell_volume | none |
| IND-ADVANCE_DECLINE_LINE | iran_market | Cumulative market breadth advance-decline line | advancers,decliners | none |

## Mathematical conventions
- VWAP uses typical price `(H+L+C)/3`; cumulative from first valid bar. Rolling VWAP uses a trailing complete window.
- MFI uses positive/negative typical-price money flow; CMF uses close-location multiplier × volume.
- Z-score, rolling standard deviation and variance use population convention (`ddof=0`).
- Rolling correlation is Pearson correlation; beta is covariance(asset simple returns, benchmark simple returns) / benchmark return variance, population denominator.
- Autocorrelation uses Pearson correlation between lagged segments inside a trailing window. Dominant cycle selects the lag with highest positive autocorrelation in the configured lag range.
- ADX uses directional movement and true-range sums in a simple rolling window (not Wilder recursive smoothing); its output is a transparent implementation variant and must not be confused with platform-specific ADX values.
- Aroon measures periods since extrema within the inclusive window. Donchian uses inclusive trailing window.
- Ichimoku returns unshifted spans; callers must apply chart displacement explicitly.
- Keltner requires EMA and ATR arrays supplied by the caller.
- Price-limit position = (close-lower)/(upper-lower); it is not clipped to [0,1], so out-of-range values remain visible.
- Order-book imbalance = (bid volume-ask volume)/(bid volume+ask volume). Retail flow imbalance = (retail net-institutional net)/(absolute retail net + absolute institutional net).
- Advance-decline line is cumulative advancers minus decliners.

## Data requirements and limitations
All inputs must be aligned series of equal length; nulls propagate where a complete calculation window is required. Negative volume/queue/count values are rejected. The engine does not fetch, resample, adjust, align, or validate source data units. No predictive or trading signals are generated.
