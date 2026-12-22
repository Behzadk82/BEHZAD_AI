"""Transparent rule-based market regime labels; diagnostics, not forecasts."""
from __future__ import annotations
import math

def classify_regimes(returns, *, window=20, trend_threshold=0.0, volatility_threshold=None, min_history_windows=5):
    if window<2 or len(returns)<window: raise ValueError("returns length must be >= window >= 2")
    if min_history_windows<1: raise ValueError("min_history_windows must be positive")
    vals=[float(x) for x in returns]
    if any(not math.isfinite(x) for x in vals): raise ValueError("returns contain non-finite values")
    result=[]; historical_vols=[]
    for end in range(window,len(vals)+1):
        w=vals[end-window:end]; mean=sum(w)/window
        vol=math.sqrt(sum((x-mean)**2 for x in w)/window)
        if volatility_threshold is not None:
            threshold=float(volatility_threshold)
        elif len(historical_vols)>=min_history_windows:
            ordered=sorted(historical_vols); threshold=ordered[len(ordered)//2]
        else:
            threshold=float("inf")
        regime="high_volatility" if vol>threshold else ("bull_trend" if mean>trend_threshold else ("bear_trend" if mean < -trend_threshold else "sideways"))
        result.append({"end_index":end-1,"mean_return":mean,"volatility":vol,
                       "volatility_threshold":threshold if math.isfinite(threshold) else None,
                       "regime":regime,"method":"rolling_mean_volatility_rule",
                       "volatility_baseline_ready":math.isfinite(threshold)})
        historical_vols.append(vol)
    return result
