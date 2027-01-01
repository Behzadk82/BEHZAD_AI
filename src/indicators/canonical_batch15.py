"""Canonical 280 — Batch 15 (Momentum): BOP, ElderForce, BullBear, PSY, SMI."""
import numpy as np


def _ema(values, period):
    """EMA — skips leading NaNs."""
    x = np.asarray(values, dtype=float)
    out = np.full(len(x), np.nan)
    if len(x) < period:
        return out
    alpha = 2.0 / (period + 1)
    first = None
    for i in range(period - 1, len(x)):
        w = x[i - period + 1:i + 1]
        if not np.all(np.isnan(w)):
            first = i
            out[i] = float(np.nanmean(w))
            break
    if first is None:
        return out
    for i in range(first + 1, len(x)):
        prev = out[i - 1]
        if np.isnan(x[i]):
            out[i] = prev
        else:
            out[i] = alpha * x[i] + (1 - alpha) * prev
    return out
    alpha = 2.0 / (period + 1)
    out[period - 1] = float(np.mean(values[:period]))
    for i in range(period, len(values)):
        if np.isnan(values[i]):
            out[i] = out[i - 1]
        else:
            out[i] = alpha * values[i] + (1 - alpha) * out[i - 1]
    return out


def bop(open_, high, low, close, period=14):
    """58: Balance of Power = SMA((Close-Open)/(High-Low), period)."""
    o = np.asarray(open_, dtype=float)
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    hl = h - l
    with np.errstate(divide='ignore', invalid='ignore'):
        bop_raw = np.where(hl > 0, (c - o) / np.where(hl > 0, hl, 1.0), 0.0)
    bop_vals = np.full(n, np.nan)
    for i in range(period - 1, n):
        bop_vals[i] = float(np.mean(bop_raw[i - period + 1:i + 1]))
    return {"bop": bop_vals, "current": float(bop_vals[-1]) if not np.isnan(bop_vals[-1]) else None}


def elder_force_index(close, volume, period=13):
    """59: Elder Force Index = EMA((C - C[-1]) * V, period)."""
    c = np.asarray(close, dtype=float)
    v = np.asarray(volume, dtype=float)
    n = len(c)
    if len(v) != n:
        raise ValueError("lengths mismatch")
    if n < period + 1:
        raise ValueError(f"need {period + 1} bars")
    force = np.zeros(n)
    for i in range(1, n):
        force[i] = (c[i] - c[i - 1]) * v[i]
    efi = _ema(force, period)
    return {"elder_force": efi, "current": float(efi[-1]) if not np.isnan(efi[-1]) else None}


def bull_bear_power(high, low, close, period=13):
    """60: Bull Bear Power = Bull Power (High - EMA) + Bear Power (Low - EMA)."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    ema = _ema(c, period)
    bull = h - ema
    bear = l - ema
    bbp = bull + bear
    return {
        "bull_power": bull,
        "bear_power": bear,
        "bbp": bbp,
        "current_bull": float(bull[-1]) if not np.isnan(bull[-1]) else None,
        "current_bear": float(bear[-1]) if not np.isnan(bear[-1]) else None,
        "current_bbp": float(bbp[-1]) if not np.isnan(bbp[-1]) else None,
    }


def psychological_line(close, period=12):
    """61: PSY = 100 * up_days / period."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1:
        raise ValueError(f"need {period + 1} bars")
    out = np.full(n, np.nan)
    for i in range(period, n):
        up = int(np.sum(np.diff(c[i - period:i + 1]) > 0))
        out[i] = 100.0 * up / period
    return {"psy": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def smi(high, low, close, k_period=14, d_period=3, ema_period=3):
    """62: Stochastic Momentum Index = 100 * (C - midpoint) / (range/2)."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < k_period + ema_period:
        raise ValueError(f"need at least {k_period + ema_period} bars")
    # distance C to midpoint of high/low
    hh = np.array([np.max(h[max(0, i - k_period + 1):i + 1]) for i in range(n)])
    ll = np.array([np.min(l[max(0, i - k_period + 1):i + 1]) for i in range(n)])
    # for i < k_period-1 we should skip; hh/ll above includes partial window
    mid = (hh + ll) / 2.0
    rng = hh - ll
    with np.errstate(divide='ignore', invalid='ignore'):
        raw_smi = np.where(rng > 0, 100.0 * (c - mid) / np.where(rng > 0, rng / 2.0, 1.0), 0.0)
    # first k_period-1 are invalid
    raw_smi[:k_period - 1] = np.nan
    # Smooth with EMA
    smi_smooth = _ema(np.nan_to_num(raw_smi, nan=0.0), ema_period)
    smi_smooth[:k_period - 1] = np.nan
    smi_signal = _ema(np.nan_to_num(smi_smooth, nan=0.0), d_period)
    smi_signal[:k_period - 1] = np.nan
    return {
        "smi": smi_smooth,
        "signal": smi_signal,
        "current": float(smi_smooth[-1]) if not np.isnan(smi_smooth[-1]) else None,
        "current_signal": float(smi_signal[-1]) if not np.isnan(smi_signal[-1]) else None,
    }
