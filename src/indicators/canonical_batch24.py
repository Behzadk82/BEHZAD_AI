"""Batch 24 — Market Breadth (241-260)."""
import numpy as np


def advance_decline_line(advances, declines):
    """241: ADL = cumsum(advances - declines)."""
    a, d = np.asarray(advances, dtype=float), np.asarray(declines, dtype=float)
    return {"adl": np.cumsum(a - d), "current": float(np.sum(a - d))}


def advance_decline_ratio(advances, declines):
    """242: AD Ratio = A / D."""
    a, d = float(advances), float(declines)
    return {"value": a / d if d > 0 else None}


def advance_decline_volume_line(vol_up, vol_dn):
    """243: AD Volume Line."""
    u, dn = np.asarray(vol_up, dtype=float), np.asarray(vol_dn, dtype=float)
    return {"ad_vol_line": np.cumsum(u - dn), "current": float(np.sum(u - dn))}


def mcclellan_oscillator(advances, declines, fast=19, slow=39):
    """244: McClellan Oscillator = EMA(A-D, fast) - EMA(A-D, slow)."""
    a, d = np.asarray(advances, dtype=float), np.asarray(declines, dtype=float)
    n = len(a)
    if n < slow: raise ValueError(f"need {slow}")
    diff = a - d

    def _ema(x, p):
        out = np.full(len(x), np.nan)
        alpha = 2.0 / (p + 1)
        out[p - 1] = float(np.mean(x[:p]))
        for i in range(p, len(x)):
            out[i] = alpha * x[i] + (1 - alpha) * out[i - 1]
        return out

    return {"mcclellan": _ema(diff, fast) - _ema(diff, slow),
            "current": float(_ema(diff, fast)[-1] - _ema(diff, slow)[-1])}


def mcclellan_summation_index(advances, declines, fast=19, slow=39):
    """245: McClellan Summation = cumsum(McClellan Osc)."""
    osc = mcclellan_oscillator(advances, declines, fast, slow)["mcclellan"]
    return {"mcclellan_sum": np.cumsum(osc), "current": float(np.nansum(osc))}


def arms_index_trin(advances, declines, up_vol, down_vol):
    """246: TRIN = (A/D) / (UpVol/DownVol)."""
    a, d = float(advances), float(declines)
    uv, dv = float(up_vol), float(down_vol)
    if d > 0 and dv > 0:
        return {"trin": (a / d) / (uv / dv)}
    return {"trin": None}


def new_highs_lows(highs, lows):
    """247: New Highs / New Lows."""
    return {"new_highs": int(highs), "new_lows": int(lows),
            "ratio": float(highs) / float(lows) if lows > 0 else None}


def high_low_index(highs, lows):
    """248: HL Index = (Highs - Lows) / (Highs + Lows) * 100."""
    total = highs + lows
    return {"value": 100.0 * (highs - lows) / total if total > 0 else None}


def bullish_percent_index(bullish_count, total):
    """249: BPI = Bullish / Total * 100."""
    return {"value": 100.0 * bullish_count / total if total > 0 else None}


def zweig_breadth_thrust(advances, declines, period=10):
    """250: Zweig Breadth Thrust."""
    a, d = np.asarray(advances, dtype=float), np.asarray(declines, dtype=float)
    n = len(a)
    if n < period: raise ValueError(f"need {period}")
    ratio = a / (a + d)
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        out[i] = float(np.mean(ratio[i - period + 1:i + 1]))
    return {"zweig": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def market_momentum(advances, declines, period=20):
    """251: Market Momentum = SMA(A-D, period)."""
    a, d = np.asarray(advances, dtype=float), np.asarray(declines, dtype=float)
    n = len(a)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        out[i] = float(np.mean(a[i - period + 1:i + 1] - d[i - period + 1:i + 1]))
    return {"market_momentum": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def market_participation_ratio(active_count, total_count):
    """252: MPR = active / total."""
    return {"value": float(active_count) / float(total_count) if total_count > 0 else None}


def up_down_volume(up_vol, down_vol):
    """253: Up/Down Volume."""
    return {"ratio": float(up_vol) / float(down_vol) if down_vol > 0 else None}


def pos_neg_symbols_ratio(pos_count, neg_count):
    """254: نسبت نمادهای مثبت به منفی"""
    return {"value": float(pos_count) / float(neg_count) if neg_count > 0 else None}


def above_ma20_pct(above_count, total):
    """255: % above MA20"""
    return {"value": 100.0 * above_count / total if total > 0 else None}


def above_ma50_pct(above_count, total):
    """256: % above MA50"""
    return {"value": 100.0 * above_count / total if total > 0 else None}


def above_ma200_pct(above_count, total):
    """257: % above MA200"""
    return {"value": 100.0 * above_count / total if total > 0 else None}


def pos_rel_strength_pct(pos_count, total):
    """258: نسبت نمادهای دارای قدرت نسبی مثبت"""
    return {"value": 100.0 * pos_count / total if total > 0 else None}


def trade_value_concentration(top_n_value, total_value):
    """259: شاخص تمرکز ارزش معاملات"""
    return {"value": float(top_n_value) / float(total_value) if total_value > 0 else None}


def industry_participation_pct(industry_change, market_change):
    """260: شاخص مشارکت صنایع در رشد بازار"""
    if market_change == 0: return {"value": None}
    return {"value": float(industry_change) / float(market_change)}
