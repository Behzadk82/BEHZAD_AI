"""Canonical 280 — Batch 18 (Volatility): remaining 16 items."""
import numpy as np


def _sma(values, period):
    out = np.full(len(values), np.nan)
    if len(values) < period: return out
    for i in range(period - 1, len(values)):
        w = values[i - period + 1:i + 1]
        if not np.all(np.isnan(w)):
            out[i] = float(np.nanmean(w))
    return out


def _ema(values, period):
    out = np.full(len(values), np.nan)
    if len(values) < period: return out
    alpha = 2.0 / (period + 1)
    first = None
    for i in range(period - 1, len(values)):
        w = values[i - period + 1:i + 1]
        if not np.all(np.isnan(w)):
            first = i; out[i] = float(np.nanmean(w)); break
    if first is None: return out
    for i in range(first + 1, len(values)):
        prev = out[i - 1]
        out[i] = prev if np.isnan(values[i]) else alpha * values[i] + (1 - alpha) * prev
    return out


def _true_range(high, low, close):
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    n = len(c)
    tr = np.zeros(n)
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    return tr


def normalized_atr(high, low, close, period=14):
    """95: Normalized ATR = ATR / C * 100."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    tr = _true_range(h, l, c)
    atr_vals = _ema(tr, period)
    with np.errstate(divide='ignore', invalid='ignore'):
        out = np.where(c > 0, 100.0 * atr_vals / c, np.nan)
    return {"normalized_atr": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def keltner_channels(high, low, close, period=20, atr_period=10, multiplier=2.0):
    """96: Keltner Channels = EMA ± multiplier * ATR."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    n = len(c)
    if n < max(period, atr_period) + 1: raise ValueError("need more data")
    tr = _true_range(h, l, c)
    atr_vals = _ema(tr, atr_period)
    mid = _ema(c, period)
    upper = mid + multiplier * atr_vals
    lower = mid - multiplier * atr_vals
    return {
        "middle": mid, "upper": upper, "lower": lower,
        "current_middle": float(mid[-1]) if not np.isnan(mid[-1]) else None,
        "current_upper": float(upper[-1]) if not np.isnan(upper[-1]) else None,
        "current_lower": float(lower[-1]) if not np.isnan(lower[-1]) else None,
    }


def donchian_channels(high, low, period=20):
    """97: Donchian Channels."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < period: raise ValueError(f"need {period}")
    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    middle = np.full(n, np.nan)
    for i in range(period - 1, n):
        hh = float(np.max(h[i - period + 1:i + 1]))
        ll = float(np.min(l[i - period + 1:i + 1]))
        upper[i] = hh; lower[i] = ll; middle[i] = (hh + ll) / 2.0
    return {
        "upper": upper, "lower": lower, "middle": middle,
        "current_upper": float(upper[-1]) if not np.isnan(upper[-1]) else None,
        "current_lower": float(lower[-1]) if not np.isnan(lower[-1]) else None,
    }


def standard_deviation(close, period=20):
    """98: Rolling standard deviation."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        out[i] = float(np.std(c[i - period + 1:i + 1], ddof=0))
    return {"std_dev": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def historical_volatility(close, period=20, annualization=252):
    """99: Historical Volatility (annualized std of log returns)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    log_ret = np.diff(np.log(c + 1e-12))
    hv = np.full(n, np.nan)
    for i in range(period, n):
        w = log_ret[i - period:i]
        hv[i] = float(np.std(w, ddof=0) * np.sqrt(annualization))
    return {"hist_vol": hv, "current": float(hv[-1]) if not np.isnan(hv[-1]) else None}


def chaikin_volatility(high, low, period=10, roc_period=10):
    """100: Chaikin Volatility = ROC of EMA(H-L)."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < period + roc_period: raise ValueError(f"need {period + roc_period}")
    hl = h - l
    ema_hl = _ema(hl, period)
    out = np.full(n, np.nan)
    for i in range(period + roc_period - 1, n):
        prev = ema_hl[i - roc_period]
        if not np.isnan(prev) and prev > 0:
            out[i] = 100.0 * (ema_hl[i] - prev) / prev
    return {"chaikin_vol": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def ulcer_index(close, period=14):
    """101: Ulcer Index."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = c[i - period + 1:i + 1]
        mx = float(np.max(w))
        dd = 100.0 * (w - mx) / mx if mx > 0 else np.zeros_like(w)
        out[i] = float(np.sqrt(np.mean(dd ** 2)))
    return {"ulcer": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def mass_index(high, low, ema_period=9, sum_period=25):
    """102: Mass Index = sum(EMA(H-L,9)/EMA(EMA(H-L,9),9), 25)."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < ema_period * 2 + sum_period: raise ValueError("need more data")
    hl = h - l
    e1 = _ema(hl, ema_period)
    e2 = _ema(e1, ema_period)
    with np.errstate(divide='ignore', invalid='ignore'):
        ratio = np.where(e2 > 0, e1 / e2, np.nan)
    out = np.full(n, np.nan)
    for i in range(sum_period - 1, n):
        w = ratio[i - sum_period + 1:i + 1]
        if not np.all(np.isnan(w)):
            out[i] = float(np.nansum(w))
    return {"mass_index": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def volatility_ratio(high, low, close, short=5, long=20):
    """103: Volatility Ratio = ATR(short) / ATR(long)."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    n = len(c)
    if n < long + 1: raise ValueError(f"need {long + 1}")
    tr = _true_range(h, l, c)
    atr_s = _ema(tr, short)
    atr_l = _ema(tr, long)
    with np.errstate(divide='ignore', invalid='ignore'):
        out = np.where(atr_l > 0, atr_s / atr_l, np.nan)
    return {"vol_ratio": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def average_range(high, low, period=14):
    """104: Average Range = SMA(H-L)."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < period: raise ValueError(f"need {period}")
    rng = h - l
    out = _sma(rng, period)
    return {"avg_range": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def true_range(high, low, close):
    """105: True Range."""
    return {"tr": _true_range(high, low, close),
            "current": float(_true_range(high, low, close)[-1])}


def ma_envelopes(close, period=20, percent=2.5):
    """106: Moving Average Envelopes."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    mid = _sma(c, period)
    upper = mid * (1 + percent / 100.0)
    lower = mid * (1 - percent / 100.0)
    return {
        "middle": mid, "upper": upper, "lower": lower,
        "current_middle": float(mid[-1]) if not np.isnan(mid[-1]) else None,
        "current_upper": float(upper[-1]) if not np.isnan(upper[-1]) else None,
        "current_lower": float(lower[-1]) if not np.isnan(lower[-1]) else None,
    }


def projection_bands(high, low, period=14):
    """107: Projection Bands — linear regression projection."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < period: raise ValueError(f"need {period}")
    x = np.arange(period, dtype=float)
    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    for i in range(period - 1, n):
        wh = h[i - period + 1:i + 1]
        wl = l[i - period + 1:i + 1]
        sh, ih = np.polyfit(x, wh, 1)
        sl, il = np.polyfit(x, wl, 1)
        upper[i] = float(sh * (period - 1) + ih)
        lower[i] = float(sl * (period - 1) + il)
    return {
        "upper": upper, "lower": lower,
        "current_upper": float(upper[-1]) if not np.isnan(upper[-1]) else None,
        "current_lower": float(lower[-1]) if not np.isnan(lower[-1]) else None,
    }


def fractal_chaos_bands(high, low, period=10):
    """108: Fractal Chaos Bands."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < period: raise ValueError(f"need {period}")
    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    for i in range(period - 1, n):
        upper[i] = float(np.max(h[i - period + 1:i + 1]))
        lower[i] = float(np.min(l[i - period + 1:i + 1]))
    return {
        "upper": upper, "lower": lower,
        "current_upper": float(upper[-1]) if not np.isnan(upper[-1]) else None,
        "current_lower": float(lower[-1]) if not np.isnan(lower[-1]) else None,
    }


def squeeze_momentum(high, low, close, period=20):
    """109: Squeeze Momentum."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    # linear regression of (C - midpoint(C, H, L))
    mid = (h + l + c) / 3.0
    out = np.full(n, np.nan)
    x = np.arange(period, dtype=float)
    for i in range(period - 1, n):
        w = c[i - period + 1:i + 1] - mid[i - period + 1:i + 1]
        slope, intercept = np.polyfit(x, w, 1)
        out[i] = float(slope * (period - 1) + intercept)
    return {"squeeze_momentum": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def relative_volatility_index(close, period=14):
    """110: Relative Volatility Index."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    # RVI: separate EMAs for up-day std dev and down-day std dev
    rets = np.diff(c)
    up_mask = rets > 0
    std_vals = np.zeros(n)
    std_vals[0] = 0.0
    for i in range(period, n):
        std_vals[i] = float(np.std(rets[i - period:i], ddof=0))
    up_std = np.where(np.concatenate([[False], up_mask]), std_vals, 0.0)
    down_std = np.where(np.concatenate([[False], up_mask]), 0.0, std_vals)
    ema_up = _ema(up_std, period)
    ema_dn = _ema(down_std, period)
    with np.errstate(divide='ignore', invalid='ignore'):
        out = np.where((ema_up + ema_dn) > 0, 100.0 * ema_up / (ema_up + ema_dn), np.nan)
    return {"rvi_vol": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}
