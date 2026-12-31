"""Canonical 280 — Batch 6: SMA, EMA, WMA, HMA, KAMA."""
import numpy as np


def sma(close, length=20):
    """1: Simple Moving Average."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < length:
        raise ValueError(f"need {length} bars")
    out = np.full(n, np.nan)
    for i in range(length - 1, n):
        out[i] = float(np.mean(c[i - length + 1:i + 1]))
    return {"sma": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def ema(close, length=20):
    """2: Exponential Moving Average."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < length:
        raise ValueError(f"need {length} bars")
    alpha = 2.0 / (length + 1)
    out = np.full(n, np.nan)
    out[length - 1] = float(np.mean(c[:length]))
    for i in range(length, n):
        out[i] = alpha * c[i] + (1 - alpha) * out[i - 1]
    return {"ema": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def wma(close, length=20):
    """3: Weighted Moving Average."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < length:
        raise ValueError(f"need {length} bars")
    weights = np.arange(1, length + 1, dtype=float)
    wsum = weights.sum()
    out = np.full(n, np.nan)
    for i in range(length - 1, n):
        out[i] = float(np.dot(c[i - length + 1:i + 1], weights) / wsum)
    return {"wma": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def hma(close, length=20):
    """8: Hull Moving Average = WMA(2*WMA(n/2) - WMA(n), sqrt(n))."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    half = max(1, length // 2)
    sqrt_n = max(1, int(round(np.sqrt(length))))
    if n < length:
        raise ValueError(f"need {length} bars")

    def _wma(values, p):
        out = np.full(len(values), np.nan)
        if len(values) < p:
            return out
        w = np.arange(1, p + 1, dtype=float)
        s = w.sum()
        for i in range(p - 1, len(values)):
            out[i] = float(np.dot(values[i - p + 1:i + 1], w) / s)
        return out

    w_half = _wma(c, half)
    w_full = _wma(c, length)
    diff = 2.0 * w_half - w_full
    out = _wma(diff, sqrt_n)
    return {"hma": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def kama(close, er_period=10, fast=2, slow=30):
    """9: Kaufman Adaptive Moving Average."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < er_period + 2:
        raise ValueError(f"need {er_period + 2} bars")
    fast_sc = 2.0 / (fast + 1)
    slow_sc = 2.0 / (slow + 1)
    out = np.full(n, np.nan)
    out[er_period] = float(c[er_period - 1])
    for i in range(er_period + 1, n):
        change = abs(c[i] - c[i - er_period])
        volatility = np.sum(np.abs(np.diff(c[i - er_period:i + 1])))
        if volatility > 0:
            er = change / volatility
        else:
            er = 0.0
        sc = (er * (fast_sc - slow_sc) + slow_sc) ** 2
        out[i] = out[i - 1] + sc * (c[i] - out[i - 1])
    return {"kama": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}
