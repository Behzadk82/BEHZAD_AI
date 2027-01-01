"""Canonical 280 — Batch 13 (Momentum): AO, AC, PPO, Fisher, InvFisher."""
import numpy as np


def _sma(values, period):
    out = np.full(len(values), np.nan)
    if len(values) < period:
        return out
    for i in range(period - 1, len(values)):
        w = values[i - period + 1:i + 1]
        if not np.all(np.isnan(w)):
            out[i] = float(np.nanmean(w))
    return out


def _ema(values, period):
    out = np.full(len(values), np.nan)
    if len(values) < period:
        return out
    alpha = 2.0 / (period + 1)
    out[period - 1] = float(np.mean(values[:period]))
    for i in range(period, len(values)):
        if np.isnan(values[i]):
            out[i] = out[i - 1]
        else:
            out[i] = alpha * values[i] + (1 - alpha) * out[i - 1]
    return out


def awesome_oscillator(high, low, fast=5, slow=34):
    """47: Awesome Oscillator = SMA(HL2,5) - SMA(HL2,34)."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    n = len(h)
    if n < slow:
        raise ValueError(f"need {slow} bars")
    hl2 = (h + l) / 2.0
    ao = _sma(hl2, fast) - _sma(hl2, slow)
    return {"ao": ao, "current": float(ao[-1]) if not np.isnan(ao[-1]) else None}


def accelerator_oscillator(high, low, period=5):
    """48: AC = AO - SMA(AO, 5)."""
    ao = awesome_oscillator(high, low)
    ao_vals = ao["ao"]
    ac = ao_vals - _sma(ao_vals, period)
    return {"ac": ac, "current": float(ac[-1]) if not np.isnan(ac[-1]) else None}


def ppo(close, fast=12, slow=26, signal=9):
    """49: Percentage Price Oscillator."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < slow + signal:
        raise ValueError(f"need {slow + signal} bars")
    ema_fast = _ema(c, fast)
    ema_slow = _ema(c, slow)
    with np.errstate(divide='ignore', invalid='ignore'):
        ppo_line = np.where(ema_slow > 0, 100.0 * (ema_fast - ema_slow) / ema_slow, np.nan)
    sig = _ema(ppo_line, signal)
    hist = ppo_line - sig
    return {
        "ppo": ppo_line,
        "signal": sig,
        "histogram": hist,
        "current": float(ppo_line[-1]) if not np.isnan(ppo_line[-1]) else None,
        "current_signal": float(sig[-1]) if not np.isnan(sig[-1]) else None,
    }


def fisher_transform(high, low, period=10):
    """51: Fisher Transform."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    n = len(h)
    if n < period:
        raise ValueError(f"need {period} bars")
    hl2 = (h + l) / 2.0
    # normalize to [-1, 1]
    x = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = hl2[i - period + 1:i + 1]
        mn = float(np.min(w)); mx = float(np.max(w))
        if mx > mn:
            x[i] = 2.0 * (hl2[i] - mn) / (mx - mn) - 1.0
    # Fisher transform
    fisher = np.full(n, np.nan)
    trigger = np.full(n, np.nan)
    prev_f = 0.0
    for i in range(n):
        if np.isnan(x[i]):
            continue
        xi = x[i]
        # clamp to [-0.999, 0.999]
        xi = max(-0.999, min(0.999, xi))
        f = 0.5 * np.log((1 + xi) / (1 - xi)) + 0.5 * prev_f
        fisher[i] = f
        prev_f = f
    # trigger = fisher shifted by 1
    trigger[1:] = fisher[:-1]
    return {
        "fisher": fisher,
        "trigger": trigger,
        "current": float(fisher[-1]) if not np.isnan(fisher[-1]) else None,
        "current_trigger": float(trigger[-1]) if not np.isnan(trigger[-1]) else None,
    }


def inverse_fisher_transform(high, low, period=10):
    """52: Inverse Fisher Transform applied to a normalized oscillator."""
    f = fisher_transform(high, low, period)
    fi = f["fisher"]
    with np.errstate(over='ignore', invalid='ignore'):
        inv = (np.exp(2 * fi) - 1) / (np.exp(2 * fi) + 1)
    return {"inv_fisher": inv, "current": float(inv[-1]) if not np.isnan(inv[-1]) else None}
