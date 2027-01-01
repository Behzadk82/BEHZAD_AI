"""Canonical 280 — Batch 17 (Volume): remaining 21 items."""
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


def volume(vol):
    """65: raw volume."""
    v = np.asarray(vol, dtype=float)
    return {"volume": v, "current": float(v[-1])}


def volume_sma(vol, period=20):
    """66: SMA of volume."""
    v = np.asarray(vol, dtype=float)
    out = _sma(v, period)
    return {"volume_sma": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def volume_ema(vol, period=20):
    """67: EMA of volume."""
    v = np.asarray(vol, dtype=float)
    out = _ema(v, period)
    return {"volume_ema": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def chaikin_oscillator(high, low, close, volume, fast=3, slow=10):
    """71: Chaikin Oscillator = EMA(A/D, fast) - EMA(A/D, slow)."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    if not (len(h) == len(l) == n == len(v)):
        raise ValueError("lengths mismatch")
    ad = np.zeros(n)
    for i in range(n):
        hl = h[i] - l[i]
        mfm = ((c[i] - l[i]) - (h[i] - c[i])) / hl if hl > 0 else 0.0
        ad[i] = (ad[i - 1] if i > 0 else 0.0) + mfm * v[i]
    out = _ema(ad, fast) - _ema(ad, slow)
    return {"chaikin_osc": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def force_index(close, volume, period=13):
    """73: Force Index = EMA((C - C[-1]) * V, period)."""
    c, v = [np.asarray(x, dtype=float) for x in (close, volume)]
    n = len(c)
    if len(v) != n: raise ValueError("length mismatch")
    force = np.zeros(n)
    for i in range(1, n): force[i] = (c[i] - c[i - 1]) * v[i]
    out = _ema(force, period)
    return {"force_index": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def eom(high, low, close, volume, period=14, scale=100000000):
    """74: Ease of Movement."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    dist = np.zeros(n)
    bv = np.zeros(n)
    for i in range(1, n):
        dist[i] = ((h[i] + l[i]) / 2.0) - ((h[i - 1] + l[i - 1]) / 2.0)
        bv[i] = v[i] / scale if scale > 0 else 0
        hl = h[i] - l[i]
        if hl > 0 and bv[i] > 0:
            emv = dist[i] / (v[i] / scale)
        else:
            emv = 0.0
    # EOM = SMA(emv, period)
    emv_vals = np.zeros(n)
    for i in range(1, n):
        hl = h[i] - l[i]
        if hl > 0 and v[i] > 0:
            emv_vals[i] = (((h[i] + l[i]) / 2.0) - ((h[i - 1] + l[i - 1]) / 2.0)) / (v[i] / scale)
    out = _sma(emv_vals, period)
    return {"eom": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def vpt(close, volume):
    """75: Volume Price Trend."""
    c, v = [np.asarray(x, dtype=float) for x in (close, volume)]
    n = len(c)
    if len(v) != n: raise ValueError("length mismatch")
    out = np.zeros(n)
    for i in range(1, n):
        if c[i - 1] > 0:
            out[i] = out[i - 1] + v[i] * (c[i] - c[i - 1]) / c[i - 1]
        else:
            out[i] = out[i - 1]
    return {"vpt": out, "current": float(out[-1])}


def vroc(volume, period=25):
    """76: Volume Rate of Change."""
    v = np.asarray(volume, dtype=float)
    n = len(v)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    out = np.full(n, np.nan)
    for i in range(period, n):
        if v[i - period] != 0:
            out[i] = 100.0 * (v[i] - v[i - period]) / v[i - period]
    return {"vroc": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def nvi(close, volume):
    """77: Negative Volume Index."""
    c, v = [np.asarray(x, dtype=float) for x in (close, volume)]
    n = len(c)
    if len(v) != n: raise ValueError("length mismatch")
    out = np.zeros(n); out[0] = 1000.0
    for i in range(1, n):
        if v[i] < v[i - 1] and c[i - 1] > 0:
            out[i] = out[i - 1] * (1.0 + (c[i] - c[i - 1]) / c[i - 1])
        else:
            out[i] = out[i - 1]
    return {"nvi": out, "current": float(out[-1])}


def pvi(close, volume):
    """78: Positive Volume Index."""
    c, v = [np.asarray(x, dtype=float) for x in (close, volume)]
    n = len(c)
    if len(v) != n: raise ValueError("length mismatch")
    out = np.zeros(n); out[0] = 1000.0
    for i in range(1, n):
        if v[i] > v[i - 1] and c[i - 1] > 0:
            out[i] = out[i - 1] * (1.0 + (c[i] - c[i - 1]) / c[i - 1])
        else:
            out[i] = out[i - 1]
    return {"pvi": out, "current": float(out[-1])}


def volume_oscillator(volume, fast=5, slow=10):
    """79: Volume Oscillator = 100*(SMA(V,fast) - SMA(V,slow))/SMA(V,slow)."""
    v = np.asarray(volume, dtype=float)
    n = len(v)
    if n < slow: raise ValueError(f"need {slow}")
    ef = _sma(v, fast); es = _sma(v, slow)
    with np.errstate(divide='ignore', invalid='ignore'):
        out = np.where(es > 0, 100.0 * (ef - es) / es, np.nan)
    return {"volume_osc": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def klinger_volume_oscillator(high, low, close, volume, fast=34, slow=55):
    """80: Klinger Volume Oscillator."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    if n < slow + 5: raise ValueError(f"need {slow + 5}")
    trend = np.zeros(n)
    dm = np.zeros(n)
    for i in range(1, n):
        trend[i] = 1 if ((h[i] + l[i] + c[i]) > (h[i - 1] + l[i - 1] + c[i - 1])) else -1
    for i in range(1, n):
        hl = h[i] - l[i]
        if hl > 0:
            dm[i] = hl
        else:
            dm[i] = 0.0
    cm = np.zeros(n)
    for i in range(1, n):
        if i == 1:
            cm[i] = dm[i]
        else:
            cm[i] = cm[i - 1] + dm[i]
    vf = np.zeros(n)
    for i in range(1, n):
        vf[i] = v[i] * abs(2 * (dm[i] / max(cm[max(0, i - 10):i + 1].mean(), 1e-9)) - 1) * trend[i] * 100.0
    kvo = _ema(vf, fast) - _ema(vf, slow)
    return {"kvo": kvo, "current": float(kvo[-1]) if not np.isnan(kvo[-1]) else None}


def price_volume_rank(close, volume):
    """81: Price Volume Rank — simple rank based on close change + volume."""
    c, v = [np.asarray(x, dtype=float) for x in (close, volume)]
    n = len(c)
    if len(v) != n: raise ValueError("length mismatch")
    out = np.full(n, np.nan)
    for i in range(1, n):
        price_up = c[i] > c[i - 1]
        vol_up = v[i] > v[i - 1]
        out[i] = 1 if price_up and vol_up else 2 if price_up else 3 if vol_up else 4
    return {"pvr": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def anchored_vwap(high, low, close, volume, anchor=0):
    """83: Anchored VWAP from anchor index."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    if not (len(h) == len(l) == n == len(v)): raise ValueError("lengths mismatch")
    if anchor < 0 or anchor >= n: raise ValueError("anchor out of range")
    tp = (h + l + c) / 3.0
    out = np.full(n, np.nan)
    cum_pv = 0.0
    cum_v = 0.0
    for i in range(anchor, n):
        cum_pv += tp[i] * v[i]
        cum_v += v[i]
        if cum_v > 0:
            out[i] = cum_pv / cum_v
    return {"avwap": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def volume_profile(high, low, close, volume, bins=20):
    """84: Volume Profile — histogram of volume by price."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    if n == 0: raise ValueError("empty")
    price_min = float(np.min(l)); price_max = float(np.max(h))
    if price_max <= price_min:
        return {"poc": float(price_min), "vah": float(price_min), "val": float(price_min), "hist": []}
    edges = np.linspace(price_min, price_max, bins + 1)
    hist = np.zeros(bins)
    for i in range(n):
        mid = (h[i] + l[i]) / 2.0
        b = int(np.clip(np.searchsorted(edges, mid, side='right') - 1, 0, bins - 1))
        hist[b] += v[i]
    poc_idx = int(np.argmax(hist))
    poc_price = (edges[poc_idx] + edges[poc_idx + 1]) / 2.0
    # VAH/VAL: 70% of volume around POC
    total = hist.sum()
    target = total * 0.7
    cum = hist[poc_idx]
    upper_i = poc_idx; lower_i = poc_idx
    while cum < target and (upper_i < bins - 1 or lower_i > 0):
        if upper_i < bins - 1: upper_i += 1; cum += hist[upper_i]
        if cum < target and lower_i > 0: lower_i -= 1; cum += hist[lower_i]
    vah_price = (edges[upper_i] + edges[upper_i + 1]) / 2.0
    val_price = (edges[lower_i] + edges[lower_i + 1]) / 2.0
    return {
        "poc": float(poc_price), "vah": float(vah_price), "val": float(val_price),
        "hist": hist.tolist(), "edges": edges.tolist(),
    }


def fixed_range_volume_profile(high, low, close, volume, start, end, bins=20):
    """85: Fixed Range Volume Profile between start and end bars."""
    return volume_profile(high[start:end], low[start:end], close[start:end], volume[start:end], bins)


def visible_range_volume_profile(high, low, close, volume, bars=50, bins=20):
    """86: Visible Range Volume Profile — last `bars`."""
    n = len(close)
    s = max(0, n - bars)
    return volume_profile(high[s:], low[s:], close[s:], volume[s:], bins)


def money_flow_volume(high, low, close, volume):
    """87: Money Flow Volume = MFM * V (cumulative)."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    if not (len(h) == len(l) == n == len(v)): raise ValueError("lengths mismatch")
    mfv = np.zeros(n)
    for i in range(n):
        hl = h[i] - l[i]
        mfm = ((c[i] - l[i]) - (h[i] - c[i])) / hl if hl > 0 else 0.0
        mfv[i] = mfm * v[i]
    return {"mfv": mfv, "current": float(mfv[-1])}


def demand_index(high, low, close, volume, period=20):
    """88: Demand Index (simplified)."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    # simplified: based on buy/sell pressure proxy
    bp = np.zeros(n)
    for i in range(1, n):
        bp[i] = (h[i] - l[i]) * v[i] if c[i] > c[i - 1] else -(h[i] - l[i]) * v[i]
    di = _ema(bp, period)
    return {"demand_index": di, "current": float(di[-1]) if not np.isnan(di[-1]) else None}


def rvol(volume, period=20):
    """89: Relative Volume = V / SMA(V, period)."""
    v = np.asarray(volume, dtype=float)
    n = len(v)
    if n < period: raise ValueError(f"need {period}")
    avg = _sma(v, period)
    with np.errstate(divide='ignore', invalid='ignore'):
        out = np.where(avg > 0, v / avg, np.nan)
    return {"rvol": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def volume_weighted_macd(close, volume, fast=12, slow=26, signal=9):
    """90: Volume Weighted MACD — MACD of VWMA-weighted close."""
    c, v = [np.asarray(x, dtype=float) for x in (close, volume)]
    n = len(c)
    if len(v) != n: raise ValueError("length mismatch")
    if n < slow + signal: raise ValueError(f"need {slow + signal}")

    # weighted close series
    wc = np.zeros(n)
    for i in range(n):
        wc[i] = c[i] * v[i]
    ema_fast = _ema(wc, fast)
    ema_slow = _ema(wc, slow)
    macd_line = ema_fast - ema_slow
    sig = _ema(macd_line, signal)
    hist = macd_line - sig
    return {
        "vw_macd": macd_line, "vw_signal": sig, "vw_hist": hist,
        "current_macd": float(macd_line[-1]) if not np.isnan(macd_line[-1]) else None,
        "current_hist": float(hist[-1]) if not np.isnan(hist[-1]) else None,
    }
