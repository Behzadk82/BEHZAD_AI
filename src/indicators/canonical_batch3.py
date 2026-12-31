"""Canonical 280 — Batch 3: CCI, Williams %R, ROC, Momentum, ADX."""
import numpy as np


def _wilder_rma(values, period):
    out = np.full(len(values), np.nan)
    if len(values) < period:
        return out
    out[period - 1] = float(np.nanmean(values[:period]))
    for i in range(period, len(values)):
        if np.isnan(values[i]):
            out[i] = out[i - 1]
        else:
            out[i] = (out[i - 1] * (period - 1) + values[i]) / period
    return out


def cci(high, low, close, period=20, constant=0.015):
    """39: CCI = (TP - SMA(TP)) / (constant * mean_deviation)."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    tp = (h + l + c) / 3.0
    cci_vals = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = tp[i - period + 1:i + 1]
        sma = float(np.mean(w))
        md = float(np.mean(np.abs(w - sma)))
        if md > 0:
            cci_vals[i] = (tp[i] - sma) / (constant * md)
    last = float(cci_vals[-1]) if not np.isnan(cci_vals[-1]) else None
    return {
        "cci": cci_vals,
        "current": last,
        "overbought": bool(last >= 100) if last is not None else False,
        "oversold": bool(last <= -100) if last is not None else False,
    }


def williams_r(high, low, close, period=14):
    """40: Williams %R = -100 * (HHn - C) / (HHn - LLn)."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    wr = np.full(n, np.nan)
    for i in range(period - 1, n):
        hh = float(np.max(h[i - period + 1:i + 1]))
        ll = float(np.min(l[i - period + 1:i + 1]))
        if hh - ll > 0:
            wr[i] = -100.0 * (hh - c[i]) / (hh - ll)
    last = float(wr[-1]) if not np.isnan(wr[-1]) else None
    return {
        "williams_r": wr,
        "current": last,
        "overbought": bool(last >= -20) if last is not None else False,
        "oversold": bool(last <= -80) if last is not None else False,
    }


def roc(close, period=12):
    """41: ROC = 100 * (C - C[n]) / C[n]."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1:
        raise ValueError(f"need {period + 1} bars")
    out = np.full(n, np.nan)
    for i in range(period, n):
        if c[i - period] != 0:
            out[i] = 100.0 * (c[i] - c[i - period]) / c[i - period]
    last = float(out[-1]) if not np.isnan(out[-1]) else None
    return {"roc": out, "current": last}


def momentum(close, period=10):
    """42: Momentum = C - C[n]."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1:
        raise ValueError(f"need {period + 1} bars")
    out = np.full(n, np.nan)
    for i in range(period, n):
        out[i] = c[i] - c[i - period]
    last = float(out[-1]) if not np.isnan(out[-1]) else None
    return {"momentum": out, "current": last}


def adx(high, low, close, period=14):
    """15: ADX — Average Directional Index (Wilder, correct warm-up)."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < 2 * period + 1:
        raise ValueError(f"need at least {2 * period + 1} bars, got {n}")

    # 1) True Range and Directional Movements (from i=1)
    tr = np.zeros(n - 1)
    plus_dm = np.zeros(n - 1)
    minus_dm = np.zeros(n - 1)
    for i in range(1, n):
        tr[i - 1] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        up = h[i] - h[i - 1]
        down = l[i - 1] - l[i]
        if up > down and up > 0:
            plus_dm[i - 1] = up
        elif down > up and down > 0:
            minus_dm[i - 1] = down

    # 2) Wilder's smoothing (RMA) — seeded with SMA of first `period` values
    def wilder_rma(values, p):
        out = np.full(len(values), np.nan)
        if len(values) < p:
            return out
        out[p - 1] = float(np.mean(values[:p]))
        for i in range(p, len(values)):
            out[i] = (out[i - 1] * (p - 1) + values[i]) / p
        return out

    tr_s = wilder_rma(tr, period)          # length n-1, valid from index period-1
    plus_s = wilder_rma(plus_dm, period)
    minus_s = wilder_rma(minus_dm, period)

    # 3) +DI, -DI, DX (aligned to original array, offset by 1)
    plus_di = np.full(n, np.nan)
    minus_di = np.full(n, np.nan)
    dx = np.full(n, np.nan)
    for i in range(n - 1):
        if not np.isnan(tr_s[i]) and tr_s[i] > 0:
            plus_di[i + 1] = 100.0 * plus_s[i] / tr_s[i]
            minus_di[i + 1] = 100.0 * minus_s[i] / tr_s[i]
            s = plus_di[i + 1] + minus_di[i + 1]
            if s > 0:
                dx[i + 1] = 100.0 * abs(plus_di[i + 1] - minus_di[i + 1]) / s

    # 4) ADX = Wilder's RMA of DX (starting where DX first becomes valid)
    first_dx = None
    for i in range(n):
        if not np.isnan(dx[i]):
            first_dx = i
            break
    adx_vals = np.full(n, np.nan)
    if first_dx is not None and first_dx + period <= n:
        # seed: SMA of first `period` valid DX values
        seed_end = first_dx + period
        seed_vals = dx[first_dx:seed_end]
        if not np.all(np.isnan(seed_vals)):
            adx_vals[seed_end - 1] = float(np.nanmean(seed_vals))
            for i in range(seed_end, n):
                prev = adx_vals[i - 1]
                if np.isnan(dx[i]):
                    adx_vals[i] = prev
                else:
                    adx_vals[i] = (prev * (period - 1) + dx[i]) / period

    last_adx = float(adx_vals[-1]) if not np.isnan(adx_vals[-1]) else None
    last_pdi = float(plus_di[-1]) if not np.isnan(plus_di[-1]) else None
    last_mdi = float(minus_di[-1]) if not np.isnan(minus_di[-1]) else None

    return {
        "adx": adx_vals,
        "plus_di": plus_di,
        "minus_di": minus_di,
        "dx": dx,
        "current_adx": last_adx,
        "current_plus_di": last_pdi,
        "current_minus_di": last_mdi,
        "trending": bool(last_adx >= 25) if last_adx is not None else False,
        "di_bullish": bool(last_pdi > last_mdi) if (last_pdi is not None and last_mdi is not None) else False,
    }
