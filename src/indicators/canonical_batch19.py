"""Canonical 280 — Batch 19 (Support/Resistance): 20 items."""
import numpy as np


def pivot_points_classic(high, low, close):
    """111: Classic Pivot Points."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    n = len(h)
    if n < 2: raise ValueError("need at least 2 bars")
    p = (h[-2] + l[-2] + c[-2]) / 3.0
    return {
        "pivot": float(p),
        "r1": float(2 * p - l[-2]),
        "s1": float(2 * p - h[-2]),
        "r2": float(p + (h[-2] - l[-2])),
        "s2": float(p - (h[-2] - l[-2])),
        "r3": float(h[-2] + 2 * (p - l[-2])),
        "s3": float(l[-2] - 2 * (h[-2] - p)),
    }


def fibonacci_pivots(high, low, close):
    """112: Fibonacci Pivot Points."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    p = (h[-2] + l[-2] + c[-2]) / 3.0
    rng = h[-2] - l[-2]
    return {
        "pivot": float(p),
        "r1": float(p + 0.382 * rng),
        "s1": float(p - 0.382 * rng),
        "r2": float(p + 0.618 * rng),
        "s2": float(p - 0.618 * rng),
        "r3": float(p + 1.0 * rng),
        "s3": float(p - 1.0 * rng),
    }


def camarilla_pivots(high, low, close):
    """113: Camarilla Pivot Points."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    rng = h[-2] - l[-2]
    return {
        "r1": float(c[-2] + rng * 1.1 / 12),
        "r2": float(c[-2] + rng * 1.1 / 6),
        "r3": float(c[-2] + rng * 1.1 / 4),
        "r4": float(c[-2] + rng * 1.1 / 2),
        "s1": float(c[-2] - rng * 1.1 / 12),
        "s2": float(c[-2] - rng * 1.1 / 6),
        "s3": float(c[-2] - rng * 1.1 / 4),
        "s4": float(c[-2] - rng * 1.1 / 2),
    }


def woodie_pivots(high, low, close):
    """114: Woodie Pivot Points."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    p = (h[-2] + l[-2] + 2 * c[-2]) / 4.0
    return {"pivot": float(p), "r1": float(2 * p - l[-2]), "s1": float(2 * p - h[-2])}


def demark_pivots(high, low, close):
    """115: DeMark Pivot Points."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    if c[-2] > c[-1]:
        x = 2 * h[-2] + l[-2] + c[-2]
    elif c[-2] < c[-1]:
        x = h[-2] + 2 * l[-2] + c[-2]
    else:
        x = h[-2] + l[-2] + 2 * c[-2]
    return {"pivot": float(x / 4), "r1": float(x / 2 - l[-2])}


def fibonacci_retracement(high, low):
    """116: Fibonacci Retracement levels."""
    h, l = float(np.max(high)), float(np.min(low))
    diff = h - l
    return {
        "0%": h, "23.6%": h - 0.236 * diff, "38.2%": h - 0.382 * diff,
        "50%": h - 0.5 * diff, "61.8%": h - 0.618 * diff,
        "78.6%": h - 0.786 * diff, "100%": l,
    }


def fibonacci_extension(high, low, retrace_high=None, retrace_low=None):
    """117: Fibonacci Extension levels."""
    h, l = float(np.max(high)), float(np.min(low))
    rh = h if retrace_high is None else retrace_high
    rl = l if retrace_low is None else retrace_low
    diff = rh - rl
    return {
        "127.2%": rh + 0.272 * diff,
        "161.8%": rh + 0.618 * diff,
        "200%": rh + 1.0 * diff,
    }


def fibonacci_time_zones(high, low):
    """118: Fibonacci Time Zones (indices)."""
    fibs = [1, 2, 3, 5, 8, 13, 21, 34, 55, 89]
    return {"zones": fibs, "current": fibs[-1]}


def fibonacci_arcs(high, low):
    """119: Fibonacci Arcs."""
    return {"note": "drawing tool — levels defined by anchor; see manual"}


def fibonacci_fans(high, low):
    """120: Fibonacci Fans."""
    h, l = float(np.max(high)), float(np.min(low))
    diff = h - l
    return {
        "38.2%": l + 0.382 * diff, "50%": l + 0.5 * diff,
        "61.8%": l + 0.618 * diff,
    }


def gann_fan(high, low):
    """121: Gann Fan."""
    return {"note": "drawing tool — based on price-time angles; see manual"}


def gann_angles(high, low):
    """122: Gann Angles."""
    return {"angles": [82.5, 75, 71.25, 63.75, 45, 26.25, 18.75, 15, 7.5]}


def donchian_sr(high, low, period=20):
    """123: Donchian Support/Resistance."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < period: raise ValueError(f"need {period}")
    return {
        "resistance": float(np.max(h[-period:])),
        "support": float(np.min(l[-period:])),
    }


def auto_support_resistance(high, low, period=10):
    """124: Auto Support/Resistance (rolling)."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < period: raise ValueError(f"need {period}")
    return {
        "resistance": float(np.max(h[-period:])),
        "support": float(np.min(l[-period:])),
    }


def dynamic_support_resistance(close, period=20):
    """125: Dynamic S/R (moving averages)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    sma = float(np.mean(c[-period:]))
    return {"dynamic_resistance": sma * 1.02, "dynamic_support": sma * 0.98, "center": sma}


def floor_trader_pivots(high, low, close):
    """126: Floor Trader Pivots."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    p = (h[-2] + l[-2] + c[-2]) / 3.0
    return {"pivot": float(p), "r1": float(2 * p - l[-2]), "s1": float(2 * p - h[-2])}


def cpr(high, low, close):
    """127: Central Pivot Range."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    p = (h[-2] + l[-2] + c[-2]) / 3.0
    bc = (h[-2] + l[-2]) / 2.0
    tc = 2 * p - bc
    return {"pivot": float(p), "top": float(tc), "bottom": float(bc)}


def supply_demand_zones(high, low, period=20):
    """128: Supply/Demand Zones (simplified)."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < period: raise ValueError(f"need {period}")
    return {
        "supply_zone": (float(np.max(h[-period:])), float(np.max(h[-period:]) * 1.02)),
        "demand_zone": (float(np.min(l[-period:]) * 0.98), float(np.min(l[-period:]))),
    }


def previous_hl(high, low, n=1):
    """129: Previous High/Low levels (n bars back)."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    if len(h) < n + 1: raise ValueError(f"need {n + 1}")
    return {"prev_high": float(h[-1 - n]), "prev_low": float(l[-1 - n])}


def weekly_monthly_pivots(high, low, close, freq=20):
    """130: Weekly/Monthly Pivot Levels."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    n = len(h)
    if n < freq: raise ValueError(f"need {freq}")
    p = (np.max(h[-freq:]) + np.min(l[-freq:]) + c[-1]) / 3.0
    rng = np.max(h[-freq:]) - np.min(l[-freq:])
    return {"pivot": float(p), "r1": float(p + rng / 2), "s1": float(p - rng / 2)}
