"""Transparent rule-based market regime labels; diagnostics, not forecasts."""
from __future__ import annotations

import math


def _finite(value, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def classify_regimes(returns, *, window=20, trend_threshold=0.0,
                     volatility_threshold=None, min_history_windows=5):
    if isinstance(window, bool) or not isinstance(window, int) or window < 2:
        raise ValueError("window must be an integer >= 2")
    if isinstance(min_history_windows, bool) or not isinstance(min_history_windows, int) or min_history_windows < 1:
        raise ValueError("min_history_windows must be a positive integer")
    if isinstance(returns, (str, bytes)):
        raise ValueError("returns must be a numeric sequence")
    try:
        values = [_finite(value, "return") for value in returns]
    except TypeError as exc:
        raise ValueError("returns must be a numeric sequence") from exc
    if len(values) < window:
        raise ValueError("returns length must be >= window >= 2")
    trend = _finite(trend_threshold, "trend_threshold")
    if trend < 0:
        raise ValueError("trend_threshold must be non-negative")
    if volatility_threshold is not None:
        volatility = _finite(volatility_threshold, "volatility_threshold")
        if volatility < 0:
            raise ValueError("volatility_threshold must be non-negative")
    else:
        volatility = None

    result = []
    historical_vols = []
    for end in range(window, len(values) + 1):
        window_values = values[end-window:end]
        mean = sum(window_values) / window
        vol = math.sqrt(sum((value - mean) ** 2 for value in window_values) / window)
        if volatility is not None:
            threshold = volatility
        elif len(historical_vols) >= min_history_windows:
            ordered = sorted(historical_vols)
            threshold = ordered[len(ordered) // 2]
        else:
            threshold = float("inf")
        regime = (
            "high_volatility" if vol > threshold else
            "bull_trend" if mean > trend else
            "bear_trend" if mean < -trend else
            "sideways"
        )
        result.append({
            "end_index": end - 1,
            "mean_return": mean,
            "volatility": vol,
            "volatility_threshold": threshold if math.isfinite(threshold) else None,
            "regime": regime,
            "method": "rolling_mean_volatility_rule",
            "volatility_baseline_ready": math.isfinite(threshold),
        })
        historical_vols.append(vol)
    return result
