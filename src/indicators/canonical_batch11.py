"""Canonical 280 — Batch 11 (Trend group 1, part 3): LR Slope, LR Indicator, TII, Chande, STC, KST, Elder Ray."""
import numpy as np


def lr_slope(close, period=14):
    """29: Linear Regression Slope."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period} bars")
    x = np.arange(period, dtype=float)
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        y = c[i - period + 1:i + 1]
        slope = float(np.polyfit(x, y, 1)[0])
        out[i] = slope
    return {"slope": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def lr_indicator(close, period=14):
    """30: Linear Regression Indicator — endpoint value of regression."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period} bars")
    x = np.arange(period, dtype=float)
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        y = c[i - period + 1:i + 1]
        slope, intercept = np.polyfit(x, y, 1)
        out[i] = float(slope * (period - 1) + intercept)
    return {"lr_indicator": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def trend_intensity_index(close, period=14):
    """31: Trend Intensity Index = 100 * up_bars / period."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1} bars")
    out = np.full(n, np.nan)
    for i in range(period, n):
        diffs = np.diff(c[i - period:i + 1])
        up = float(np.sum(diffs > 0))
        out[i] = 100.0 * up / period
    return {"tii": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def chande_trend_meter(close, period=14):
    """32: Chande Trend Meter (simplified version)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < 2 * period + 1: raise ValueError(f"need at least {2 * period + 1} bars")
    out = np.full(n, np.nan)
    for i in range(period, n):
        window = c[i - period:i + 1]
        diffs = np.diff(window)
        up = diffs[diffs > 0].sum() if np.any(diffs > 0) else 0.0
        down = -diffs[diffs < 0].sum() if np.any(diffs < 0) else 0.0
        total = up + down
        if total > 0:
            out[i] = up / total * 100.0
        else:
            out[i] = 50.0
    return {"ctm": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def stc(close, fast=23, slow=50, cycle=10):
    """33: Schaff Trend Cycle. Guaranteed value output (no NaN at end)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < slow + cycle * 2:
        raise ValueError(f"need at least {slow + cycle * 2} bars")

    def ema(x, period):
        out = np.full(len(x), np.nan)
        alpha = 2.0 / (period + 1)
        out[period - 1] = float(np.mean(x[:period]))
        for i in range(period, len(x)):
            out[i] = alpha * x[i] + (1 - alpha) * out[i - 1]
        return out

    def stoch(arr, period):
        out = np.full(len(arr), 50.0)  # default 50 (neutral)
        for i in range(period - 1, len(arr)):
            w = arr[i - period + 1:i + 1]
            mn = float(np.min(w))
            mx = float(np.max(w))
            if mx > mn:
                out[i] = 100.0 * (arr[i] - mn) / (mx - mn)
        return out

    # MACD line
    macd_vals = ema(c, fast) - ema(c, slow)
    # replace NaN with 0
    macd_vals = np.where(np.isnan(macd_vals), 0.0, macd_vals)

    # Stoch1 + smooth + Stoch2 + smooth
    s1 = stoch(macd_vals, cycle)
    s2 = ema(s1, max(2, cycle // 2))
    s2 = np.where(np.isnan(s2), 50.0, s2)
    s3 = stoch(s2, cycle)
    out = ema(s3, max(2, cycle // 2))

    return {"stc": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}

def kst(close, r1=10, r2=15, r3=20, r4=30, sm1=10, sm2=10, sm3=10, sm4=15):
    """34: Know Sure Thing."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    maxp = max(r4, sm4) + r4
    if n < maxp: raise ValueError(f"need at least {maxp} bars")

    def _roc(x, p):
        out = np.full(len(x), np.nan)
        for i in range(p, len(x)):
            if x[i - p] != 0:
                out[i] = 100.0 * (x[i] - x[i - p]) / x[i - p]
        return out

    def _sma(x, p):
        out = np.full(len(x), np.nan)
        for i in range(p - 1, len(x)):
            w = x[i - p + 1:i + 1]
            if not np.all(np.isnan(w)):
                out[i] = float(np.nanmean(w))
        return out

    rc1 = _sma(_roc(c, r1), sm1)
    rc2 = _sma(_roc(c, r2), sm2)
    rc3 = _sma(_roc(c, r3), sm3)
    rc4 = _sma(_roc(c, r4), sm4)
    kst_line = 1 * rc1 + 2 * rc2 + 3 * rc3 + 4 * rc4
    return {"kst": kst_line, "current": float(kst_line[-1]) if not np.isnan(kst_line[-1]) else None}


def elder_ray(high, low, close, period=13):
    """35: Elder Ray Index = Bull Power, Bear Power."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period} bars")
    ema = np.full(n, np.nan)
    alpha = 2.0 / (period + 1)
    ema[period - 1] = float(np.mean(c[:period]))
    for i in range(period, n):
        ema[i] = alpha * c[i] + (1 - alpha) * ema[i - 1]
    bull = h - ema
    bear = l - ema
    return {
        "bull_power": bull, "bear_power": bear,
        "current_bull": float(bull[-1]) if not np.isnan(bull[-1]) else None,
        "current_bear": float(bear[-1]) if not np.isnan(bear[-1]) else None,
    }
