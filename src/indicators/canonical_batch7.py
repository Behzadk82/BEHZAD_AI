"""Canonical 280 — Batch 7: Ichimoku, TRIX, DEMA, TEMA, VWMA."""
import numpy as np


def _ema(values, period):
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
        if not np.isnan(x[i]):
            prev = out[i - 1]
            out[i] = x[i] if np.isnan(prev) else alpha * x[i] + (1 - alpha) * prev
    return out

def ichimoku(high, low, tenkan=9, kijun=26, senkou_b=52, displacement=26):
    """20: Ichimoku Kinko Hyo."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    n = len(h)
    if n < senkou_b:
        raise ValueError(f"need {senkou_b} bars")

    def _midpoint(period):
        out = np.full(n, np.nan)
        for i in range(period - 1, n):
            out[i] = (float(np.max(h[i - period + 1:i + 1])) + float(np.min(l[i - period + 1:i + 1]))) / 2.0
        return out

    tenkan_line = _midpoint(tenkan)
    kijun_line = _midpoint(kijun)
    senkou_a_base = (tenkan_line + kijun_line) / 2.0
    senkou_b_base = _midpoint(senkou_b)

    # shift forward by displacement (as the real chart shows)
    senkou_a = np.full(n, np.nan)
    senkou_b = np.full(n, np.nan)
    for i in range(n - displacement):
        senkou_a[i + displacement] = senkou_a_base[i]
        senkou_b[i + displacement] = senkou_b_base[i]

    # chikou = close shifted backward by displacement
    chikou = np.full(n, np.nan)
    for i in range(displacement, n):
        chikou[i - displacement] = h[i]  # approximation

    cloud_bullish = bool(senkou_a[-1] > senkou_b[-1]) if not (np.isnan(senkou_a[-1]) or np.isnan(senkou_b[-1])) else False

    return {
        "tenkan": tenkan_line,
        "kijun": kijun_line,
        "senkou_a": senkou_a,
        "senkou_b": senkou_b,
        "chikou": chikou,
        "current_tenkan": float(tenkan_line[-1]) if not np.isnan(tenkan_line[-1]) else None,
        "current_kijun": float(kijun_line[-1]) if not np.isnan(kijun_line[-1]) else None,
        "current_senkou_a": float(senkou_a[-1]) if not np.isnan(senkou_a[-1]) else None,
        "current_senkou_b": float(senkou_b[-1]) if not np.isnan(senkou_b[-1]) else None,
        "cloud_bullish": cloud_bullish,
    }


def trix(close, period=15, signal=9):
    """24: TRIX = 1-period ROC of triple-EMA."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < 3 * period + signal:
        raise ValueError(f"need {3 * period + signal} bars")
    e1 = _ema(c, period)
    e2 = _ema(e1, period)
    e3 = _ema(e2, period)
    # TRIX = 100 * (e3[i] - e3[i-1]) / e3[i-1]
    tr = np.full(n, np.nan)
    for i in range(1, n):
        if not np.isnan(e3[i]) and not np.isnan(e3[i - 1]) and e3[i - 1] != 0:
            tr[i] = 100.0 * (e3[i] - e3[i - 1]) / e3[i - 1]
    sig = _ema(tr, signal)
    hist = tr - sig
    return {
        "trix": tr,
        "signal": sig,
        "histogram": hist,
        "current": float(tr[-1]) if not np.isnan(tr[-1]) else None,
        "current_signal": float(sig[-1]) if not np.isnan(sig[-1]) else None,
    }


def dema(close, period=20):
    """6: Double Exponential Moving Average = 2*EMA - EMA(EMA)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    e1 = _ema(c, period)
    e2 = _ema(e1, period)
    out = 2.0 * e1 - e2
    return {"dema": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def tema(close, period=20):
    """7: Triple Exponential Moving Average = 3*EMA - 3*EMA(EMA) + EMA(EMA(EMA))."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < 2 * period:
        raise ValueError(f"need {2 * period} bars")
    e1 = _ema(c, period)
    e2 = _ema(e1, period)
    e3 = _ema(e2, period)
    out = 3.0 * e1 - 3.0 * e2 + e3
    return {"tema": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def vwma(close, volume, period=20):
    """4: Volume Weighted Moving Average."""
    c = np.asarray(close, dtype=float)
    v = np.asarray(volume, dtype=float)
    n = len(c)
    if len(v) != n:
        raise ValueError("lengths mismatch")
    if n < period:
        raise ValueError(f"need {period} bars")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        cw = c[i - period + 1:i + 1]
        vw = v[i - period + 1:i + 1]
        vsum = vw.sum()
        if vsum > 0:
            out[i] = float((cw * vw).sum() / vsum)
    return {"vwma": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}
