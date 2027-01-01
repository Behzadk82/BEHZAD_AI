"""Canonical 280 — Batch 14 (Momentum): ConnorsRSI, CMO, QStick, RelMom, PriceOsc."""
import numpy as np


def _rma(values, period):
    out = np.full(len(values), np.nan)
    if len(values) < period:
        return out
    out[period - 1] = float(np.mean(values[:period]))
    for i in range(period, len(values)):
        if np.isnan(values[i]):
            out[i] = out[i - 1]
        else:
            out[i] = (out[i - 1] * (period - 1) + values[i]) / period
    return out


def _sma(values, period):
    out = np.full(len(values), np.nan)
    if len(values) < period:
        return out
    for i in range(period - 1, len(values)):
        w = values[i - period + 1:i + 1]
        if not np.all(np.isnan(w)):
            out[i] = float(np.nanmean(w))
    return out


def _rsi(close, period):
    c = np.asarray(close, dtype=float)
    n = len(c)
    delta = np.diff(c, prepend=c[0])
    gains = np.where(delta > 0, delta, 0.0)
    losses = np.where(delta < 0, -delta, 0.0)
    ag = _rma(gains, period)
    al = _rma(losses, period)
    with np.errstate(divide='ignore', invalid='ignore'):
        rs = np.where(al > 0, ag / np.where(al > 0, al, 1.0), np.inf)
        rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi = np.where(al == 0, 100.0, rsi)
    rsi[:period] = np.nan
    return rsi


def connors_rsi(close, rsi_period=3, streak_period=2, rank_period=100):
    """53: Connors RSI = (RSI(3) + RSI_streak(2) + PercentRank(100)) / 3."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < max(rsi_period, streak_period, rank_period) + 5:
        raise ValueError("need more data")
    # RSI(3)
    rsi1 = _rsi(c, rsi_period)
    # Consecutive streaks
    streak = np.zeros(n)
    for i in range(1, n):
        if c[i] > c[i - 1]:
            streak[i] = (streak[i - 1] + 1) if streak[i - 1] > 0 else 1
        elif c[i] < c[i - 1]:
            streak[i] = (streak[i - 1] - 1) if streak[i - 1] < 0 else -1
        else:
            streak[i] = 0
    # RSI of streaks
    streak_rsi = _rsi(streak, streak_period)
    # Percent rank
    rank = np.full(n, np.nan)
    for i in range(rank_period, n):
        window = c[i - rank_period:i]
        rank[i] = 100.0 * np.sum(window < c[i]) / rank_period
    crsi = (rsi1 + streak_rsi + rank) / 3.0
    return {"connors_rsi": crsi, "current": float(crsi[-1]) if not np.isnan(crsi[-1]) else None}


def cmo(close, period=14):
    """54: Chande Momentum Oscillator = 100*(UpSum - DownSum)/(UpSum + DownSum)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1:
        raise ValueError(f"need {period + 1} bars")
    delta = np.diff(c, prepend=c[0])
    gains = np.where(delta > 0, delta, 0.0)
    losses = np.where(delta < 0, -delta, 0.0)
    cmo_vals = np.full(n, np.nan)
    for i in range(period, n):
        up_sum = float(gains[i - period + 1:i + 1].sum())
        down_sum = float(losses[i - period + 1:i + 1].sum())
        total = up_sum + down_sum
        if total > 0:
            cmo_vals[i] = 100.0 * (up_sum - down_sum) / total
    return {"cmo": cmo_vals, "current": float(cmo_vals[-1]) if not np.isnan(cmo_vals[-1]) else None}


def qstick(open_, close, period=10):
    """55: QStick = SMA(Close - Open, period)."""
    o = np.asarray(open_, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    diff = c - o
    qs = _sma(diff, period)
    return {"qstick": qs, "current": float(qs[-1]) if not np.isnan(qs[-1]) else None}


def relative_momentum(close, period=12):
    """56: Relative Momentum."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1:
        raise ValueError(f"need {period + 1} bars")
    out = np.full(n, np.nan)
    for i in range(period, n):
        prev = c[i - period]
        if prev != 0:
            out[i] = (c[i] - prev) / prev * 100.0
    return {"rel_momentum": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def price_oscillator(close, fast=12, slow=26):
    """57: Price Oscillator = (EMA_fast - EMA_slow) / EMA_slow * 100."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < slow + 5:
        raise ValueError(f"need at least {slow + 5} bars")

    def _ema(x, p):
        out = np.full(len(x), np.nan)
        alpha = 2.0 / (p + 1)
        out[p - 1] = float(np.mean(x[:p]))
        for i in range(p, len(x)):
            out[i] = alpha * x[i] + (1 - alpha) * out[i - 1]
        return out

    ef = _ema(c, fast)
    es = _ema(c, slow)
    with np.errstate(divide='ignore', invalid='ignore'):
        osc = np.where(es > 0, 100.0 * (ef - es) / es, np.nan)
    return {"price_oscillator": osc, "current": float(osc[-1]) if not np.isnan(osc[-1]) else None}
