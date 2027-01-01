"""Canonical 280 — Batch 9 (Trend group 1, part 1): SMMA, ALMA, ZLEMA, McGinley, ADXR."""
import numpy as np


def smma(close, period=20):
    """5: Smoothed Moving Average (Wilder RMA)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    out = np.full(n, np.nan)
    out[period - 1] = float(np.mean(c[:period]))
    for i in range(period, n):
        out[i] = (out[i - 1] * (period - 1) + c[i]) / period
    return {"smma": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def alma(close, period=20, offset=0.85, sigma=6.0):
    """10: Arnaud Legoux Moving Average."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    m = offset * (period - 1)
    s = period / sigma
    w = np.exp(-((np.arange(period) - m) ** 2) / (2 * s ** 2))
    wsum = w.sum()
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        out[i] = float(np.dot(c[i - period + 1:i + 1], w) / wsum)
    return {"alma": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def zlema(close, period=20):
    """11: Zero Lag EMA = EMA(C + (C - EMA(lag)))."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    lag = (period - 1) // 2
    if n < lag + period:
        raise ValueError(f"need at least {lag + period} bars")
    alpha = 2.0 / (period + 1)
    # build de-lagged series
    dl = np.full(n, np.nan)
    for i in range(lag, n):
        dl[i] = 2 * c[i] - c[i - lag]
    out = np.full(n, np.nan)
    first = None
    for i in range(period - 1, n):
        w = dl[i - period + 1:i + 1]
        if not np.all(np.isnan(w)):
            first = i
            out[i] = float(np.nanmean(w))
            break
    if first is None:
        return {"zlema": out, "current": None}
    for i in range(first + 1, n):
        if not np.isnan(dl[i]):
            prev = out[i - 1]
            out[i] = dl[i] if np.isnan(prev) else alpha * dl[i] + (1 - alpha) * prev
    return {"zlema": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def mcginley_dynamic(close, period=14):
    """12: McGinley Dynamic = MD[i-1] + (C[i] - MD[i-1]) / (k * (C/MD[i-1])^4)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    out = np.full(n, np.nan)
    out[0] = c[0]
    k = 0.6
    for i in range(1, n):
        if out[i - 1] != 0 and c[i] != 0:
            ratio = c[i] / out[i - 1]
            denom = k * (ratio ** 4)
            out[i] = out[i - 1] + (c[i] - out[i - 1]) / denom if denom != 0 else out[i - 1]
        else:
            out[i] = out[i - 1]
    return {"mcginley": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def adxr(high, low, close, period=14):
    """16: ADXR = (ADX[t] + ADX[t-period]) / 2."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < 2 * period + 1:
        raise ValueError(f"need at least {2 * period + 1} bars")

    def _wilder_rma(values, p):
        out = np.full(len(values), np.nan)
        if len(values) < p:
            return out
        out[p - 1] = float(np.mean(values[:p]))
        for i in range(p, len(values)):
            out[i] = (out[i - 1] * (p - 1) + values[i]) / p
        return out

    tr = np.zeros(n - 1)
    pdm = np.zeros(n - 1)
    mdm = np.zeros(n - 1)
    for i in range(1, n):
        tr[i - 1] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        up = h[i] - h[i - 1]
        down = l[i - 1] - l[i]
        if up > down and up > 0: pdm[i - 1] = up
        elif down > up and down > 0: mdm[i - 1] = down

    tr_s = _wilder_rma(tr, period)
    pl_s = _wilder_rma(pdm, period)
    mn_s = _wilder_rma(mdm, period)

    pdi = np.full(n, np.nan)
    mdi = np.full(n, np.nan)
    dx = np.full(n, np.nan)
    for i in range(n - 1):
        if not np.isnan(tr_s[i]) and tr_s[i] > 0:
            pdi[i + 1] = 100.0 * pl_s[i] / tr_s[i]
            mdi[i + 1] = 100.0 * mn_s[i] / tr_s[i]
            s = pdi[i + 1] + mdi[i + 1]
            if s > 0:
                dx[i + 1] = 100.0 * abs(pdi[i + 1] - mdi[i + 1]) / s

    first_dx = next((i for i in range(n) if not np.isnan(dx[i])), None)
    adx = np.full(n, np.nan)
    if first_dx is not None and first_dx + period <= n:
        seed_end = first_dx + period
        seed_vals = dx[first_dx:seed_end]
        if not np.all(np.isnan(seed_vals)):
            adx[seed_end - 1] = float(np.nanmean(seed_vals))
            for i in range(seed_end, n):
                prev = adx[i - 1]
                adx[i] = prev if np.isnan(dx[i]) else (prev * (period - 1) + dx[i]) / period

    adxr_out = np.full(n, np.nan)
    for i in range(period, n):
        if not np.isnan(adx[i]) and not np.isnan(adx[i - period]):
            adxr_out[i] = (adx[i] + adx[i - period]) / 2.0
    return {"adxr": adxr_out, "current": float(adxr_out[-1]) if not np.isnan(adxr_out[-1]) else None}
