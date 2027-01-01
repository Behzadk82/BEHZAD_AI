"""Canonical 280 — Batch 10 (Trend group 1, part 2): Alligator, Gator, MARibbon, GMMA."""
import numpy as np


def _smma(c, period):
    out = np.full(len(c), np.nan)
    if len(c) < period: return out
    out[period - 1] = float(np.mean(c[:period]))
    for i in range(period, len(c)):
        out[i] = (out[i - 1] * (period - 1) + c[i]) / period
    return out


def alligator(close, jaw=13, teeth=8, lips=5):
    """25: Bill Williams Alligator = 3 SMMAs with different periods and shifts."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < max(jaw, teeth, lips) + 8:
        raise ValueError("need more bars")
    jaw_line = _smma(c, jaw)
    teeth_line = _smma(c, teeth)
    lips_line = _smma(c, lips)
    # apply standard shifts (jaw +8, teeth +5, lips +3 forward)
    def _shift(arr, k):
        out = np.full(len(arr), np.nan)
        for i in range(k, len(arr)):
            out[i] = arr[i - k]
        return out
    return {
        "jaw": _shift(jaw_line, 8),
        "teeth": _shift(teeth_line, 5),
        "lips": _shift(lips_line, 3),
        "current_jaw": float(_shift(jaw_line, 8)[-1]) if not np.isnan(_shift(jaw_line, 8)[-1]) else None,
    }


def gator_oscillator(close, jaw=13, teeth=8, lips=5):
    """26: Gator Oscillator = differences of Alligator."""
    a = alligator(close, jaw, teeth, lips)
    n = len(a["jaw"])
    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    for i in range(1, n):
        if not np.isnan(a["jaw"][i]) and not np.isnan(a["teeth"][i]):
            upper[i] = abs(a["jaw"][i] - a["teeth"][i])
        if not np.isnan(a["teeth"][i]) and not np.isnan(a["lips"][i]):
            lower[i] = -abs(a["teeth"][i] - a["lips"][i])
    return {"upper": upper, "lower": lower,
            "current_upper": float(upper[-1]) if not np.isnan(upper[-1]) else None,
            "current_lower": float(lower[-1]) if not np.isnan(lower[-1]) else None}


def ma_ribbon(close, periods=(20, 50, 100, 200)):
    """27: Moving Average Ribbon — multiple SMAs."""
    c = np.asarray(close, dtype=float)
    out = {}
    for p in periods:
        if len(c) < p: continue
        arr = np.full(len(c), np.nan)
        for i in range(p - 1, len(c)):
            arr[i] = float(np.mean(c[i - p + 1:i + 1]))
        out[f"sma_{p}"] = arr
        out[f"current_sma_{p}"] = float(arr[-1]) if not np.isnan(arr[-1]) else None
    return out


def gmma(close, short_periods=(3, 5, 8, 10, 12, 15), long_periods=(30, 35, 40, 45, 50, 60)):
    """28: Guppy Multiple Moving Average."""
    c = np.asarray(close, dtype=float)
    if len(c) < max(long_periods):
        raise ValueError(f"need at least {max(long_periods)} bars")
    short_emas = {}
    long_emas = {}
    for p in short_periods:
        arr = np.full(len(c), np.nan)
        alpha = 2.0 / (p + 1)
        arr[p - 1] = float(np.mean(c[:p]))
        for i in range(p, len(c)):
            arr[i] = alpha * c[i] + (1 - alpha) * arr[i - 1]
        short_emas[f"ema_{p}"] = arr
    for p in long_periods:
        arr = np.full(len(c), np.nan)
        alpha = 2.0 / (p + 1)
        arr[p - 1] = float(np.mean(c[:p]))
        for i in range(p, len(c)):
            arr[i] = alpha * c[i] + (1 - alpha) * arr[i - 1]
        long_emas[f"ema_{p}"] = arr
    # compression detection: spread of last values
    s_last = [short_emas[f"ema_{p}"][-1] for p in short_periods if not np.isnan(short_emas[f"ema_{p}"][-1])]
    l_last = [long_emas[f"ema_{p}"][-1] for p in long_periods if not np.isnan(long_emas[f"ema_{p}"][-1])]
    compression = (max(s_last) - min(s_last)) < (max(l_last) - min(l_last)) * 0.3 if (s_last and l_last) else False
    return {
        **short_emas, **long_emas,
        "compression": bool(compression),
        "bullish": bool(np.mean(s_last) > np.mean(l_last)) if (s_last and l_last) else False,
    }
