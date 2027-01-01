"""Canonical 280 — Batch 16 (Momentum): KDJ, DMI Oscillator."""
import numpy as np


def _wilder_rma(values, p):
    out = np.full(len(values), np.nan)
    if len(values) < p:
        return out
    out[p - 1] = float(np.mean(values[:p]))
    for i in range(p, len(values)):
        if np.isnan(values[i]):
            out[i] = out[i - 1]
        else:
            out[i] = (out[i - 1] * (p - 1) + values[i]) / p
    return out


def kdj(high, low, close, period=9, k_smooth=3, d_smooth=3):
    """63: KDJ = K, D, J (J = 3K - 2D)."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    rsv = np.full(n, np.nan)
    for i in range(period - 1, n):
        hh = float(np.max(h[i - period + 1:i + 1]))
        ll = float(np.min(l[i - period + 1:i + 1]))
        if hh > ll:
            rsv[i] = 100.0 * (c[i] - ll) / (hh - ll)
        else:
            rsv[i] = 50.0
    k = np.full(n, np.nan)
    d = np.full(n, np.nan)
    j = np.full(n, np.nan)
    prev_k = 50.0
    prev_d = 50.0
    for i in range(period - 1, n):
        if np.isnan(rsv[i]):
            continue
        # K = 2/3 * prev_K + 1/3 * RSV
        k[i] = 2.0 / 3.0 * prev_k + 1.0 / 3.0 * rsv[i]
        d[i] = 2.0 / 3.0 * prev_d + 1.0 / 3.0 * k[i]
        j[i] = 3 * k[i] - 2 * d[i]
        prev_k = k[i]
        prev_d = d[i]
    return {
        "k": k,
        "d": d,
        "j": j,
        "current_k": float(k[-1]) if not np.isnan(k[-1]) else None,
        "current_d": float(d[-1]) if not np.isnan(d[-1]) else None,
        "current_j": float(j[-1]) if not np.isnan(j[-1]) else None,
    }


def dmi_oscillator(high, low, close, period=14):
    """64: DMI Oscillator = +DI - -DI."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < 2 * period + 1:
        raise ValueError(f"need at least {2 * period + 1} bars")

    tr = np.zeros(n - 1)
    pdm = np.zeros(n - 1)
    mdm = np.zeros(n - 1)
    for i in range(1, n):
        tr[i - 1] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        up = h[i] - h[i - 1]
        down = l[i - 1] - l[i]
        if up > down and up > 0:
            pdm[i - 1] = up
        elif down > up and down > 0:
            mdm[i - 1] = down

    tr_s = _wilder_rma(tr, period)
    pl_s = _wilder_rma(pdm, period)
    mn_s = _wilder_rma(mdm, period)

    pdi = np.full(n, np.nan)
    mdi = np.full(n, np.nan)
    for i in range(n - 1):
        if not np.isnan(tr_s[i]) and tr_s[i] > 0:
            pdi[i + 1] = 100.0 * pl_s[i] / tr_s[i]
            mdi[i + 1] = 100.0 * mn_s[i] / tr_s[i]

    osc = pdi - mdi
    return {
        "dmi_oscillator": osc,
        "current": float(osc[-1]) if not np.isnan(osc[-1]) else None,
    }
