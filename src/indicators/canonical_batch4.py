"""Canonical 280 — Batch 4: OBV, VWAP, MFI, A/D, CMF."""
import numpy as np


def obv(close, volume):
    """68: OBV = cumulative volume based on price direction."""
    c = np.asarray(close, dtype=float)
    v = np.asarray(volume, dtype=float)
    n = len(c)
    if len(v) != n:
        raise ValueError("close and volume length mismatch")
    out = np.zeros(n)
    for i in range(1, n):
        if c[i] > c[i - 1]:
            out[i] = out[i - 1] + v[i]
        elif c[i] < c[i - 1]:
            out[i] = out[i - 1] - v[i]
        else:
            out[i] = out[i - 1]
    return {"obv": out, "current": float(out[-1])}


def vwap(high, low, close, volume, anchor=None):
    """82: VWAP = sum(TP * V) / sum(V). Anchor reset optional."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    v = np.asarray(volume, dtype=float)
    n = len(c)
    if not (len(h) == len(l) == n == len(v)):
        raise ValueError("input lengths mismatch")
    tp = (h + l + c) / 3.0
    cum_pv = np.cumsum(tp * v)
    cum_v = np.cumsum(v)
    with np.errstate(divide='ignore', invalid='ignore'):
        vwap_vals = np.where(cum_v > 0, cum_pv / cum_v, np.nan)
    if anchor is not None and 0 < anchor < n:
        cum_pv = np.cumsum(tp[anchor:] * v[anchor:])
        cum_v = np.cumsum(v[anchor:])
        with np.errstate(divide='ignore', invalid='ignore'):
            vwap_vals[anchor:] = np.where(cum_v > 0, cum_pv / cum_v, np.nan)
        vwap_vals[:anchor] = np.nan
    last = float(vwap_vals[-1]) if not np.isnan(vwap_vals[-1]) else None
    return {"vwap": vwap_vals, "current": last}


def mfi(high, low, close, volume, period=14):
    """72: MFI = 100 - 100 / (1 + pos_flow/neg_flow)."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    v = np.asarray(volume, dtype=float)
    n = len(c)
    if n < period + 1:
        raise ValueError(f"need {period + 1} bars")
    tp = (h + l + c) / 3.0
    mf = tp * v
    pos_flow = np.zeros(n)
    neg_flow = np.zeros(n)
    for i in range(1, n):
        if tp[i] > tp[i - 1]:
            pos_flow[i] = mf[i]
        elif tp[i] < tp[i - 1]:
            neg_flow[i] = mf[i]
    mfi_vals = np.full(n, np.nan)
    for i in range(period, n):
        pos = pos_flow[i - period + 1:i + 1].sum()
        neg = neg_flow[i - period + 1:i + 1].sum()
        if neg > 0:
            ratio = pos / neg
            mfi_vals[i] = 100.0 - 100.0 / (1.0 + ratio)
        elif pos > 0:
            mfi_vals[i] = 100.0
        else:
            mfi_vals[i] = 50.0
    last = float(mfi_vals[-1]) if not np.isnan(mfi_vals[-1]) else None
    return {
        "mfi": mfi_vals,
        "current": last,
        "overbought": bool(last >= 80) if last is not None else False,
        "oversold": bool(last <= 20) if last is not None else False,
    }


def accumulation_distribution(high, low, close, volume):
    """69: A/D = cumulative MFM * V."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    v = np.asarray(volume, dtype=float)
    n = len(c)
    if not (len(h) == len(l) == n == len(v)):
        raise ValueError("lengths mismatch")
    ad = np.zeros(n)
    for i in range(n):
        hl = h[i] - l[i]
        if hl > 0:
            mfm = ((c[i] - l[i]) - (h[i] - c[i])) / hl
        else:
            mfm = 0.0
        mfv = mfm * v[i]
        ad[i] = (ad[i - 1] if i > 0 else 0.0) + mfv
    return {"ad_line": ad, "current": float(ad[-1])}


def cmf(high, low, close, volume, period=20):
    """70: Chaikin Money Flow = sum(MFM*V) / sum(V)."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    v = np.asarray(volume, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    mfv = np.zeros(n)
    for i in range(n):
        hl = h[i] - l[i]
        if hl > 0:
            mfm = ((c[i] - l[i]) - (h[i] - c[i])) / hl
        else:
            mfm = 0.0
        mfv[i] = mfm * v[i]
    cmf_vals = np.full(n, np.nan)
    for i in range(period - 1, n):
        vsum = v[i - period + 1:i + 1].sum()
        if vsum > 0:
            cmf_vals[i] = mfv[i - period + 1:i + 1].sum() / vsum
    last = float(cmf_vals[-1]) if not np.isnan(cmf_vals[-1]) else None
    return {"cmf": cmf_vals, "current": last, "bullish": bool(last > 0) if last is not None else False}
