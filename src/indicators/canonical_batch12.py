"""Canonical 280 — Batch 12 (Momentum): StochRSI, TSI, RMI, RVI, Ultimate."""
import numpy as np


def _rma(values, period):
    """RMA (Wilder) — skips leading NaNs."""
    x = np.asarray(values, dtype=float)
    out = np.full(len(x), np.nan)
    if len(x) < period:
        return out
    # scan for first period-window with at least 1 valid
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
            out[i] = (prev * (period - 1) + x[i]) / period
    return out
    out[period - 1] = float(np.mean(values[:period]))
    for i in range(period, len(values)):
        if np.isnan(values[i]):
            out[i] = out[i - 1]
        else:
            out[i] = (out[i - 1] * (period - 1) + values[i]) / period
    return out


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


def _rsi_core(close, period):
    c = np.asarray(close, dtype=float)
    n = len(c)
    delta = np.diff(c, prepend=c[0])
    gains = np.where(delta > 0, delta, 0.0)
    losses = np.where(delta < 0, -delta, 0.0)
    avg_gain = _rma(gains, period)
    avg_loss = _rma(losses, period)
    with np.errstate(divide='ignore', invalid='ignore'):
        rs = np.where(avg_loss > 0, avg_gain / np.where(avg_loss > 0, avg_loss, 1.0), np.inf)
        rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi = np.where(avg_loss == 0, 100.0, rsi)
    rsi[:period] = np.nan
    return rsi


def stoch_rsi(close, rsi_period=14, stoch_period=14, k_smooth=3, d_smooth=3):
    """38: Stochastic RSI."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < rsi_period + stoch_period:
        raise ValueError(f"need at least {rsi_period + stoch_period} bars")
    rsi_vals = _rsi_core(c, rsi_period)
    stoch_rsi_vals = np.full(n, np.nan)
    for i in range(stoch_period - 1, n):
        w = rsi_vals[i - stoch_period + 1:i + 1]
        wv = w[~np.isnan(w)]
        if len(wv) < 2: continue
        mn = float(wv.min()); mx = float(wv.max())
        if mx > mn and not np.isnan(rsi_vals[i]):
            stoch_rsi_vals[i] = 100.0 * (rsi_vals[i] - mn) / (mx - mn)
    # K = SMA of stoch_rsi
    k_line = np.full(n, np.nan)
    for i in range(stoch_period + k_smooth - 2, n):
        w = stoch_rsi_vals[i - k_smooth + 1:i + 1]
        wv = w[~np.isnan(w)]
        if len(wv) == k_smooth:
            k_line[i] = float(np.mean(wv))
    # D = SMA of K
    d_line = np.full(n, np.nan)
    for i in range(stoch_period + k_smooth + d_smooth - 3, n):
        w = k_line[i - d_smooth + 1:i + 1]
        wv = w[~np.isnan(w)]
        if len(wv) == d_smooth:
            d_line[i] = float(np.mean(wv))
    return {
        "stoch_rsi": stoch_rsi_vals,
        "k": k_line,
        "d": d_line,
        "current_k": float(k_line[-1]) if not np.isnan(k_line[-1]) else None,
        "current_d": float(d_line[-1]) if not np.isnan(d_line[-1]) else None,
    }


def tsi(close, long=25, short=13, signal=13):
    """43: True Strength Index."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < long + short:
        raise ValueError(f"need {long + short} bars")
    delta = np.diff(c, prepend=c[0])
    # double EMA
    ema1_m = _ema(delta, long)
    ema2_m = _ema(ema1_m, short)
    ema1_a = _ema(np.abs(delta), long)
    ema2_a = _ema(ema1_a, short)
    with np.errstate(divide='ignore', invalid='ignore'):
        tsi_vals = 100.0 * np.where(ema2_a > 0, ema2_m / np.where(ema2_a > 0, ema2_a, 1.0), np.nan)
    sig_line = _ema(tsi_vals, signal)
    return {
        "tsi": tsi_vals,
        "signal": sig_line,
        "current": float(tsi_vals[-1]) if not np.isnan(tsi_vals[-1]) else None,
        "current_signal": float(sig_line[-1]) if not np.isnan(sig_line[-1]) else None,
    }


def rmi(close, period=14, momentum_period=4):
    """44: Relative Momentum Index (RSI with momentum)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + momentum_period:
        raise ValueError(f"need {period + momentum_period} bars")
    delta = np.full(n, np.nan)
    for i in range(momentum_period, n):
        delta[i] = c[i] - c[i - momentum_period]
    gains = np.where(delta > 0, delta, 0.0)
    losses = np.where(delta < 0, -delta, 0.0)
    # RMA from momentum_period
    gains[:momentum_period] = np.nan
    losses[:momentum_period] = np.nan
    # Use simple average instead of RMA to avoid NaN propagation
    avg_gain = np.full(n, np.nan)
    avg_loss = np.full(n, np.nan)
    seed_idx = momentum_period + period - 1
    if seed_idx >= n:
        raise ValueError("not enough data")
    avg_gain[seed_idx] = float(np.nanmean(gains[momentum_period:seed_idx + 1]))
    avg_loss[seed_idx] = float(np.nanmean(losses[momentum_period:seed_idx + 1]))
    for i in range(seed_idx + 1, n):
        if not np.isnan(delta[i]):
            avg_gain[i] = (avg_gain[i - 1] * (period - 1) + gains[i]) / period
            avg_loss[i] = (avg_loss[i - 1] * (period - 1) + losses[i]) / period
        else:
            avg_gain[i] = avg_gain[i - 1]
            avg_loss[i] = avg_loss[i - 1]
    with np.errstate(divide='ignore', invalid='ignore'):
        rs = np.where(avg_loss > 0, avg_gain / np.where(avg_loss > 0, avg_loss, 1.0), np.inf)
        rmi_vals = 100.0 - 100.0 / (1.0 + rs)
    rmi_vals = np.where(avg_loss == 0, 100.0, rmi_vals)
    return {"rmi": rmi_vals, "current": float(rmi_vals[-1]) if not np.isnan(rmi_vals[-1]) else None}


def rvi(high, low, close, period=10):
    """45: Relative Vigor Index (numerators = close-open)."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 3:
        raise ValueError(f"need {period + 3} bars")
    num = c - l  # approximation: close - low
    den = h - l
    num = np.where(den > 0, num, 0.0)
    den = np.where(den > 0, den, 1.0)
    # smoothing: sum of 4
    num_s = np.full(n, np.nan)
    den_s = np.full(n, np.nan)
    for i in range(3, n):
        num_s[i] = num[i] + 2 * num[i - 1] + 2 * num[i - 2] + num[i - 3]
        den_s[i] = den[i] + 2 * den[i - 1] + 2 * den[i - 2] + den[i - 3]
    rvi_vals = np.full(n, np.nan)
    for i in range(period + 2, n):
        ns = np.nanmean(num_s[i - period + 1:i + 1])
        ds = np.nanmean(den_s[i - period + 1:i + 1])
        if ds > 0:
            rvi_vals[i] = ns / ds
    return {"rvi": rvi_vals, "current": float(rvi_vals[-1]) if not np.isnan(rvi_vals[-1]) else None}


def ultimate_oscillator(high, low, close, p1=7, p2=14, p3=28):
    """46: Ultimate Oscillator."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < p3 + 1:
        raise ValueError(f"need {p3 + 1} bars")
    bp = np.zeros(n)
    tr = np.zeros(n)
    for i in range(1, n):
        bp[i] = c[i] - min(l[i], c[i - 1])
        tr[i] = max(h[i], c[i - 1]) - min(l[i], c[i - 1])
    uo_vals = np.full(n, np.nan)
    for i in range(p3, n):
        bp1 = bp[i - p1 + 1:i + 1].sum()
        tr1 = tr[i - p1 + 1:i + 1].sum()
        bp2 = bp[i - p2 + 1:i + 1].sum()
        tr2 = tr[i - p2 + 1:i + 1].sum()
        bp3 = bp[i - p3 + 1:i + 1].sum()
        tr3 = tr[i - p3 + 1:i + 1].sum()
        avg7 = bp1 / tr1 if tr1 > 0 else 0
        avg14 = bp2 / tr2 if tr2 > 0 else 0
        avg28 = bp3 / tr3 if tr3 > 0 else 0
        uo_vals[i] = 100.0 * (4 * avg7 + 2 * avg14 + avg28) / 7.0
    last = float(uo_vals[-1]) if not np.isnan(uo_vals[-1]) else None
    return {
        "uo": uo_vals,
        "current": last,
        "overbought": bool(last >= 70) if last is not None else False,
        "oversold": bool(last <= 30) if last is not None else False,
    }
