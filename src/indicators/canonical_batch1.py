"""Canonical 280 — Batch 1 implementations.

IDs:
- 21  Aroon
- 22  Aroon Oscillator
- 23  Vortex Indicator
- 50  DPO (Detrended Price Oscillator)
- 170 Price Channel
"""
import numpy as np


def _validate_hl(high, low, period):
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    if h.shape != l.shape:
        raise ValueError("high/low shapes must match")
    if period < 1:
        raise ValueError("period must be >= 1")
    if len(h) < period:
        raise ValueError(f"need at least {period} bars")
    return h, l


def aroon(high, low, period=25):
    """21: Aroon Indicator."""
    h, l = _validate_hl(high, low, period)
    n = len(h)
    up = np.full(n, np.nan)
    down = np.full(n, np.nan)
    for i in range(period - 1, n):
        win_h = h[i - period + 1 : i + 1]
        win_l = l[i - period + 1 : i + 1]
        argmax_h = int(np.argmax(win_h))
        argmin_l = int(np.argmin(win_l))
        bars_since_high = period - 1 - argmax_h
        bars_since_low = period - 1 - argmin_l
        up[i] = 100.0 * (period - bars_since_high) / period
        down[i] = 100.0 * (period - bars_since_low) / period
    return {"aroon_up": up, "aroon_down": down}


def aroon_oscillator(high, low, period=25):
    """22: Aroon Oscillator = Aroon Up - Aroon Down."""
    r = aroon(high, low, period)
    return {"aroon_oscillator": r["aroon_up"] - r["aroon_down"]}


def vortex(high, low, close, period=14):
    """23: Vortex Indicator."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    if not (len(h) == len(l) == len(c)):
        raise ValueError("high/low/close same length required")
    if period < 1:
        raise ValueError("period must be >= 1")
    n = len(h)
    if n < period + 1:
        return {"vi_plus": np.full(n, np.nan), "vi_minus": np.full(n, np.nan)}
    tr = np.full(n, np.nan)
    vp = np.full(n, np.nan)
    vm = np.full(n, np.nan)
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i-1]), abs(l[i] - c[i-1]))
        vp[i] = abs(h[i] - l[i-1])
        vm[i] = abs(l[i] - h[i-1])
    vi_p = np.full(n, np.nan)
    vi_m = np.full(n, np.nan)
    for i in range(period, n):
        s_tr = np.nansum(tr[i - period + 1 : i + 1])
        s_vp = np.nansum(vp[i - period + 1 : i + 1])
        s_vm = np.nansum(vm[i - period + 1 : i + 1])
        if s_tr > 0:
            vi_p[i] = s_vp / s_tr
            vi_m[i] = s_vm / s_tr
    return {"vi_plus": vi_p, "vi_minus": vi_m}


def dpo(close, period=20):
    """50: DPO — Detrended Price Oscillator."""
    c = np.asarray(close, dtype=float)
    if period < 1:
        raise ValueError("period must be >= 1")
    shift = period // 2 + 1
    n = len(c)
    out = np.full(n, np.nan)
    for i in range(period + shift - 1, n):
        sma = np.mean(c[i - period + 1 - shift : i + 1 - shift])
        out[i] = c[i] - sma
    return {"dpo": out}


def price_channel(high, low, period=20):
    """170: Price Channel."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    if len(h) != len(l):
        raise ValueError("high/low shapes must match")
    if period < 1:
        raise ValueError("period must be >= 1")
    n = len(h)
    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    for i in range(period - 1, n):
        upper[i] = np.max(h[i - period + 1 : i + 1])
        lower[i] = np.min(l[i - period + 1 : i + 1])
    return {"upper": upper, "lower": lower}
