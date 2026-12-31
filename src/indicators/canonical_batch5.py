"""Canonical 280 — Batch 5: Bollinger components, DMI, PSAR, Supertrend."""
import numpy as np


def bollinger_pct_b(close, length=20, multiplier=2.0):
    """93: Bollinger %B."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < length:
        raise ValueError(f"need {length} bars")
    pct_b = np.full(n, np.nan)
    bandwidth = np.full(n, np.nan)
    for i in range(length - 1, n):
        w = c[i - length + 1:i + 1]
        m = float(np.mean(w))
        s = float(np.std(w, ddof=0))
        upper = m + multiplier * s
        lower = m - multiplier * s
        if upper - lower > 0:
            pct_b[i] = (c[i] - lower) / (upper - lower)
            bandwidth[i] = (upper - lower) / m if m != 0 else np.nan
    return {
        "pct_b": pct_b,
        "bandwidth": bandwidth,
        "current_pct_b": float(pct_b[-1]) if not np.isnan(pct_b[-1]) else None,
        "current_bandwidth": float(bandwidth[-1]) if not np.isnan(bandwidth[-1]) else None,
        "squeeze": bool(bandwidth[-1] < 0.05) if not np.isnan(bandwidth[-1]) else False,
    }


def dmi(high, low, close, period=14):
    """17: DMI — Directional Movement Index."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1:
        raise ValueError(f"need {period + 1} bars")

    def rma(values, p):
        out = np.full(len(values), np.nan)
        if len(values) < p:
            return out
        out[p - 1] = float(np.nanmean(values[:p]))
        for i in range(p, len(values)):
            if np.isnan(values[i]):
                out[i] = out[i - 1]
            else:
                out[i] = (out[i - 1] * (p - 1) + values[i]) / p
        return out

    tr = np.full(n, np.nan)
    plus_dm = np.zeros(n)
    minus_dm = np.zeros(n)
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        up = h[i] - h[i - 1]
        down = l[i - 1] - l[i]
        if up > down and up > 0:
            plus_dm[i] = up
        elif down > up and down > 0:
            minus_dm[i] = down

    tr_s = np.concatenate([[np.nan], rma(tr[1:], period)])
    pl_s = np.concatenate([[np.nan], rma(plus_dm[1:], period)])
    mn_s = np.concatenate([[np.nan], rma(minus_dm[1:], period)])

    plus_di = np.full(n, np.nan)
    minus_di = np.full(n, np.nan)
    for i in range(n):
        if not np.isnan(tr_s[i]) and tr_s[i] > 0:
            plus_di[i] = 100.0 * pl_s[i] / tr_s[i]
            minus_di[i] = 100.0 * mn_s[i] / tr_s[i]

    last_p = float(plus_di[-1]) if not np.isnan(plus_di[-1]) else None
    last_m = float(minus_di[-1]) if not np.isnan(minus_di[-1]) else None
    return {
        "plus_di": plus_di,
        "minus_di": minus_di,
        "current_plus_di": last_p,
        "current_minus_di": last_m,
        "bullish": bool(last_p > last_m) if (last_p is not None and last_m is not None) else False,
    }


def parabolic_sar(high, low, af_start=0.02, af_step=0.02, af_max=0.2):
    """18: Parabolic SAR."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    n = len(h)
    if n < 2:
        raise ValueError("need at least 2 bars")
    sar = np.full(n, np.nan)
    af = af_start
    is_long = h[1] > h[0]
    ep = h[0] if is_long else l[0]
    sar[0] = l[0] if is_long else h[0]
    sar[1] = sar[0]

    for i in range(2, n):
        if is_long:
            sar[i] = sar[i - 1] + af * (ep - sar[i - 1])
            sar[i] = min(sar[i], l[i - 1], l[i - 2])
            if h[i] > ep:
                ep = h[i]
                af = min(af + af_step, af_max)
            if l[i] < sar[i]:
                is_long = False
                sar[i] = ep
                ep = l[i]
                af = af_start
        else:
            sar[i] = sar[i - 1] + af * (ep - sar[i - 1])
            sar[i] = max(sar[i], h[i - 1], h[i - 2])
            if l[i] < ep:
                ep = l[i]
                af = min(af + af_step, af_max)
            if h[i] > sar[i]:
                is_long = True
                sar[i] = ep
                ep = h[i]
                af = af_start
    return {
        "sar": sar,
        "current": float(sar[-1]) if not np.isnan(sar[-1]) else None,
        "is_long": bool(is_long),
    }


def supertrend(high, low, close, period=10, multiplier=3.0):
    """19: Supertrend."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1:
        raise ValueError(f"need {period + 1} bars")

    # ATR Wilder
    tr = np.full(n, np.nan)
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr = np.full(n, np.nan)
    atr[period] = float(np.nanmean(tr[1:period + 1]))
    for i in range(period + 1, n):
        atr[i] = (atr[i - 1] * (period - 1) + tr[i]) / period

    hl2 = (h + l) / 2.0
    final_upper = np.full(n, np.nan)
    final_lower = np.full(n, np.nan)
    trend = np.zeros(n, dtype=int)
    for i in range(period, n):
        if np.isnan(atr[i]):
            continue
        bu = hl2[i] + multiplier * atr[i]
        bl = hl2[i] - multiplier * atr[i]
        if i == period:
            final_upper[i] = bu
            final_lower[i] = bl
            trend[i] = 1 if c[i] > hl2[i] else -1
        else:
            # basic upper/lower
            if bu < final_upper[i - 1] or c[i - 1] > final_upper[i - 1]:
                final_upper[i] = bu
            else:
                final_upper[i] = final_upper[i - 1]
            if bl > final_lower[i - 1] or c[i - 1] < final_lower[i - 1]:
                final_lower[i] = bl
            else:
                final_lower[i] = final_lower[i - 1]
            # trend
            if trend[i - 1] == 1 and c[i] < final_lower[i]:
                trend[i] = -1
            elif trend[i - 1] == -1 and c[i] > final_upper[i]:
                trend[i] = 1
            else:
                trend[i] = trend[i - 1]

    st_line = np.where(trend == 1, final_lower, final_upper)
    return {
        "supertrend": st_line,
        "upper": final_upper,
        "lower": final_lower,
        "trend": trend,
        "current": float(st_line[-1]) if not np.isnan(st_line[-1]) else None,
        "current_trend": int(trend[-1]),
    }
