"""Canonical 280 — Batch 21 (Market Structure 151-170)."""
import numpy as np


def zigzag(high, low, threshold_pct=5.0):
    """151: ZigZag — simplified."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < 3: raise ValueError("need 3 bars")
    pivots = []
    direction = 0
    last_pivot = h[0]
    last_idx = 0
    for i in range(1, n):
        if direction == 0:
            if (h[i] - last_pivot) / last_pivot * 100 >= threshold_pct:
                pivots.append((last_idx, "L", float(last_pivot)))
                last_pivot = h[i]; last_idx = i; direction = 1
            elif (last_pivot - l[i]) / last_pivot * 100 >= threshold_pct:
                pivots.append((last_idx, "H", float(last_pivot)))
                last_pivot = l[i]; last_idx = i; direction = -1
        elif direction == 1:
            if h[i] > last_pivot:
                last_pivot = h[i]; last_idx = i
            elif (last_pivot - l[i]) / last_pivot * 100 >= threshold_pct:
                pivots.append((last_idx, "H", float(last_pivot)))
                last_pivot = l[i]; last_idx = i; direction = -1
        else:
            if l[i] < last_pivot:
                last_pivot = l[i]; last_idx = i
            elif (h[i] - last_pivot) / last_pivot * 100 >= threshold_pct:
                pivots.append((last_idx, "L", float(last_pivot)))
                last_pivot = h[i]; last_idx = i; direction = 1
    return {"pivots": pivots, "count": len(pivots)}


def fractals(high, low, window=2):
    """152: Fractals."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < 2 * window + 1: raise ValueError("need more bars")
    fh = []; fl = []
    for i in range(window, n - window):
        if h[i] == np.max(h[i - window:i + window + 1]):
            fh.append(i)
        if l[i] == np.min(l[i - window:i + window + 1]):
            fl.append(i)
    return {"fractal_highs": fh, "fractal_lows": fl,
            "current_count": len(fh) + len(fl)}


def bill_williams_fractals(high, low, window=2):
    """153: Bill Williams Fractals — same as 152."""
    return fractals(high, low, window)


def swing_hl(high, low, window=5):
    """154: Swing High/Low."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < 2 * window + 1: raise ValueError("need more bars")
    sh = []; sl = []
    for i in range(window, n - window):
        if h[i] == np.max(h[i - window:i + window + 1]):
            sh.append((i, float(h[i])))
        if l[i] == np.min(l[i - window:i + window + 1]):
            sl.append((i, float(l[i])))
    return {"swing_highs": sh, "swing_lows": sl,
            "current_swing_high": sh[-1][1] if sh else None,
            "current_swing_low": sl[-1][1] if sl else None}


def market_structure(high, low, window=5):
    """155: Market Structure (HH/HL/LH/LL)."""
    sw = swing_hl(high, low, window)
    sh = sw["swing_highs"]; sl = sw["swing_lows"]
    structure = []
    for i in range(1, min(len(sh), len(sl))):
        if sh[i][1] > sh[i - 1][1]:
            structure.append(("HH", sh[i][0]))
        else:
            structure.append(("LH", sh[i][0]))
        if sl[i][1] > sl[i - 1][1]:
            structure.append(("HL", sl[i][0]))
        else:
            structure.append(("LL", sl[i][0]))
    return {"structure": structure, "current": structure[-1] if structure else None}


def higher_high(high, window=5):
    """156: Higher High detector."""
    sw = swing_hl(high, low=high, window=window)
    sh = sw["swing_highs"]
    if len(sh) < 2: return {"hh": False, "current": None}
    hh = sh[-1][1] > sh[-2][1]
    return {"hh": bool(hh), "current": sh[-1][1]}


def higher_low(low, window=5):
    """157: Higher Low detector."""
    sw = swing_hl(high=low, low=low, window=window)
    sl = sw["swing_lows"]
    if len(sl) < 2: return {"hl": False, "current": None}
    hl = sl[-1][1] > sl[-2][1]
    return {"hl": bool(hl), "current": sl[-1][1]}


def lower_high(high, window=5):
    """158: Lower High detector."""
    sw = swing_hl(high, low=high, window=window)
    sh = sw["swing_highs"]
    if len(sh) < 2: return {"lh": False, "current": None}
    return {"lh": bool(sh[-1][1] < sh[-2][1]), "current": sh[-1][1]}


def lower_low(low, window=5):
    """159: Lower Low detector."""
    sw = swing_hl(high=low, low=low, window=window)
    sl = sw["swing_lows"]
    if len(sl) < 2: return {"ll": False, "current": None}
    return {"ll": bool(sl[-1][1] < sl[-2][1]), "current": sl[-1][1]}


def bos(high, low, window=5):
    """160: Break of Structure."""
    sw = swing_hl(high, low, window)
    sh = sw["swing_highs"]; sl = sw["swing_lows"]
    h = np.asarray(high, dtype=float); l = np.asarray(low, dtype=float)
    current_price = float(h[-1])
    if len(sh) >= 1 and current_price > sh[-1][1]:
        return {"bos": "bullish", "level": sh[-1][1]}
    if len(sl) >= 1 and float(l[-1]) < sl[-1][1]:
        return {"bos": "bearish", "level": sl[-1][1]}
    return {"bos": None, "level": None}


def choch(high, low, window=5):
    """161: Change of Character."""
    ms = market_structure(high, low, window)
    structure = ms["structure"]
    if len(structure) < 2:
        return {"choch": False, "current": None}
    last = structure[-1][0]; prev = structure[-2][0]
    if (prev in ("HH", "HL") and last in ("LH", "LL")) or \
       (prev in ("LH", "LL") and last in ("HH", "HL")):
        return {"choch": True, "current": last}
    return {"choch": False, "current": last}


def fair_value_gap(high, low, window=3):
    """162: Fair Value Gap detector."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < window: raise ValueError(f"need {window}")
    fvgs = []
    for i in range(window, n):
        if l[i] > h[i - window]:
            fvgs.append(("bullish", i, float(h[i - window]), float(l[i])))
        if h[i] < l[i - window]:
            fvgs.append(("bearish", i, float(h[i]), float(l[i - window])))
    return {"fvgs": fvgs, "current": fvgs[-1] if fvgs else None}


def order_blocks(high, low, close, window=3):
    """163: Order Blocks (simplified — last big reversal)."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    n = len(c)
    if n < window: raise ValueError(f"need {window}")
    blocks = []
    for i in range(window, n):
        # bullish: previous bar down, current bar big up
        if c[i - window] > c[i - window + 1] and c[i] > c[i - 1] * 1.02:
            blocks.append(("bullish", i, float(l[i - window]), float(h[i - window])))
        elif c[i - window] < c[i - window + 1] and c[i] < c[i - 1] * 0.98:
            blocks.append(("bearish", i, float(l[i - window]), float(h[i - window])))
    return {"blocks": blocks, "current": blocks[-1] if blocks else None}


def liquidity_zones(high, low, window=10):
    """164: Liquidity Zones — extreme highs/lows."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < window: raise ValueError(f"need {window}")
    return {
        "upper_liquidity": float(np.max(h[-window:])),
        "lower_liquidity": float(np.min(l[-window:])),
    }


def equal_hl(high, low, tolerance_pct=0.5, window=10):
    """165: Equal Highs/Lows."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    n = len(h)
    if n < window: raise ValueError(f"need {window}")
    tol = tolerance_pct / 100.0
    h_max = float(np.max(h[-window:]))
    l_min = float(np.min(l[-window:]))
    eq_h = sum(1 for x in h[-window:] if abs(x - h_max) / h_max < tol)
    eq_l = sum(1 for x in l[-window:] if abs(x - l_min) / l_min < tol)
    return {"equal_highs": eq_h, "equal_lows": eq_l}


def previous_day_hl(high, low, bars_per_day=1):
    """166: Previous Day High/Low."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    if len(h) < bars_per_day * 2: raise ValueError("need more bars")
    return {
        "prev_day_high": float(np.max(h[-2 * bars_per_day:-bars_per_day])),
        "prev_day_low": float(np.min(l[-2 * bars_per_day:-bars_per_day])),
    }


def previous_week_hl(high, low, bars_per_week=5):
    """167: Previous Week High/Low."""
    return previous_day_hl(high, low, bars_per_week)


def opening_range(high, low, n_bars=5):
    """168: Opening Range."""
    h, l = np.asarray(high, dtype=float), np.asarray(low, dtype=float)
    if len(h) < n_bars: raise ValueError(f"need {n_bars}")
    return {
        "opening_high": float(np.max(h[:n_bars])),
        "opening_low": float(np.min(l[:n_bars])),
    }


def gap_detection(high, low, close, threshold_pct=0.5):
    """169: Gap Detection."""
    h, l, c = [np.asarray(x, dtype=float) for x in (high, low, close)]
    n = len(c)
    if n < 2: raise ValueError("need 2 bars")
    gaps = []
    for i in range(1, n):
        if c[i - 1] < l[i] and (l[i] - c[i - 1]) / c[i - 1] * 100 > threshold_pct:
            gaps.append(("gap_up", i, float(c[i - 1]), float(l[i])))
        elif c[i - 1] > h[i] and (c[i - 1] - h[i]) / c[i - 1] * 100 > threshold_pct:
            gaps.append(("gap_down", i, float(h[i]), float(c[i - 1])))
    return {"gaps": gaps, "current": gaps[-1] if gaps else None}


def price_channel(high, low, period=20):
    """170: Price Channel (cross-ref to batch1 as 170)."""
    from src.indicators.canonical_batch1 import price_channel as _pc
    return _pc(high, low, period)
