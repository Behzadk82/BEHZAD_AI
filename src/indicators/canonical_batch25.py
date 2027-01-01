"""Batch 25 — Composite (261-280)."""
import numpy as np
from src.indicators.canonical_batch24 import (
    advance_decline_ratio, high_low_index,
)


def ichimoku_signals(close, high, low):
    """261: Ichimoku Signals composite."""
    from src.indicators.canonical_batch7 import ichimoku
    r = ichimoku(high, low)
    price = float(close[-1])
    tenkan = r.get("current_tenkan")
    kijun = r.get("current_kijun")
    signals = []
    if tenkan and kijun:
        if tenkan > kijun: signals.append("tk_bull")
        else: signals.append("tk_bear")
    if tenkan and price > tenkan: signals.append("above_tenkan")
    if kijun and price > kijun: signals.append("above_kijun")
    if r.get("cloud_bullish"): signals.append("cloud_bull")
    return {"signals": signals, "count": len(signals)}


def macd_rsi_composite(close):
    """262: MACD + RSI Composite."""
    from src.indicators.canonical_batch2 import macd, rsi
    m = macd(close)
    r = rsi(close)
    score = 0
    if m.get("bullish_cross"): score += 1
    if r.get("current") and r["current"] > 50: score += 1
    if r.get("current") and r["current"] > 70: score += 0.5
    if r.get("current") and r["current"] < 30: score -= 0.5
    return {"score": score, "macd": m.get("current_macd"), "rsi": r.get("current")}


def rsi_volume_composite(close, volume):
    """263: RSI + Volume Composite."""
    from src.indicators.canonical_batch2 import rsi
    r = rsi(close)
    v = np.asarray(volume, dtype=float)
    vol_avg = float(np.mean(v[-20:])) if len(v) >= 20 else float(np.mean(v))
    vol_ratio = float(v[-1]) / vol_avg if vol_avg > 0 else 1.0
    score = 0
    if r.get("current") and r["current"] > 50: score += 1
    if vol_ratio > 1.5: score += 1
    return {"score": score, "rsi": r.get("current"), "vol_ratio": vol_ratio}


def trend_strength_composite(high, low, close):
    """264: Trend Strength Composite."""
    from src.indicators.canonical_batch3 import adx
    try:
        a = adx(high, low, close)
        return {"score": a.get("current_adx"), "trending": a.get("trending", False)}
    except Exception:
        return {"score": None, "trending": False}


def momentum_composite(close):
    """265: Momentum Composite."""
    from src.indicators.canonical_batch3 import roc, momentum
    from src.indicators.canonical_batch2 import rsi
    r = rsi(close)
    rc = roc(close)
    m = momentum(close)
    score = 0
    if r.get("current") and r["current"] > 50: score += 1
    if rc.get("current") and rc["current"] > 0: score += 1
    if m.get("current") and m["current"] > 0: score += 1
    return {"score": score, "components": {"rsi": r.get("current"), "roc": rc.get("current"), "momentum": m.get("current")}}


def volume_flow_composite(high, low, close, volume):
    """266: Volume Flow Composite."""
    from src.indicators.canonical_batch4 import mfi, cmf
    m = mfi(high, low, close, volume)
    c = cmf(high, low, close, volume)
    score = 0
    if m.get("current") and m["current"] > 50: score += 1
    if c.get("current") and c["current"] > 0: score += 1
    return {"score": score, "mfi": m.get("current"), "cmf": c.get("current")}


def smart_money_composite(high, low, close, volume):
    """267: Smart Money Composite."""
    from src.indicators.canonical_batch20 import smart_money_flow, cvd
    smf = smart_money_flow(high, low, close, volume)
    cd = cvd(high, low, close, volume)
    score = 0
    if smf.get("current") and smf["current"] > 0: score += 1
    if cd.get("current") and cd["current"] > 0: score += 1
    return {"score": score, "smf": smf.get("current"), "cvd": cd.get("current")}


def market_sentiment_index(high, low, close, volume):
    """268: Market Sentiment Index."""
    from src.indicators.canonical_batch2 import rsi
    from src.indicators.canonical_batch4 import mfi
    r = rsi(close)
    m = mfi(high, low, close, volume)
    score = 0
    if r.get("current"): score += (r["current"] - 50) / 50
    if m.get("current"): score += (m["current"] - 50) / 50
    score = max(-1, min(1, score / 2))
    return {"score": score, "sentiment": "bullish" if score > 0.2 else "bearish" if score < -0.2 else "neutral"}


def technical_score(high, low, close, volume):
    """269: Technical Score — combined."""
    scores = []
    scores.append(macd_rsi_composite(close)["score"])
    scores.append(momentum_composite(close)["score"])
    scores.append(volume_flow_composite(high, low, close, volume)["score"])
    total = sum(scores)
    return {"score": total, "max": 9, "pct": total / 9 * 100 if scores else None}


def multi_timeframe_confirmation(high, low, close):
    """270: Multi-Timeframe Confirmation."""
    from src.indicators.canonical_batch2 import rsi
    signals = []
    for p in [14, 21, 50]:
        if len(close) >= p + 1:
            r = rsi(close, min(p, 14))
            if r.get("current"):
                signals.append(1 if r["current"] > 50 else -1)
    if not signals: return {"score": 0}
    score = sum(signals) / len(signals)
    return {"score": score, "confirmed": abs(score) > 0.5}


def relative_strength_ranking(symbols_returns):
    """271: Relative Strength Ranking."""
    if not symbols_returns: return {"ranking": []}
    ranked = sorted(symbols_returns.items(), key=lambda x: x[1], reverse=True)
    return {"ranking": ranked[:10]}


def trend_confirmation_index(close):
    """272: Trend Confirmation Index."""
    from src.indicators.canonical_batch2 import rsi
    r = rsi(close)
    score = 0
    if r.get("current"):
        if 50 < r["current"] < 70: score = 1
        elif r["current"] > 70: score = 0.5
        elif 30 < r["current"] < 50: score = -0.5
        elif r["current"] < 30: score = -1
    return {"score": score}


def breakout_probability_score(high, low, close):
    """273: Breakout Probability Score."""
    from src.indicators.canonical_batch3 import adx
    try:
        a = adx(high, low, close)
        adx_val = a.get("current_adx") or 0
        # probability proxy: high ADX + price above resistance
        close_max = float(np.max(close[-20:])) if len(close) >= 20 else float(np.max(close))
        near_high = float(close[-1]) > close_max * 0.95
        score = min(100, adx_val * 2 + (50 if near_high else 0))
        return {"score": score, "prob_proxy": score / 100}
    except Exception:
        return {"score": None}


def reversal_detection_score(high, low, close):
    """274: Reversal Detection Score."""
    from src.indicators.canonical_batch2 import rsi
    r = rsi(close)
    score = 0
    if r.get("current"):
        if r["current"] > 80: score = -0.8
        elif r["current"] < 20: score = 0.8
    return {"score": score}


def divergence_detection_score(close):
    """275: Divergence Detection Score."""
    from src.indicators.canonical_batch2 import rsi
    r = rsi(close)
    # simplified: check recent divergence
    if len(close) < 30: return {"score": 0}
    prices = np.asarray(close[-30:], dtype=float)
    rsi_vals = np.asarray(r["rsi"][-30:], dtype=float)
    valid = ~np.isnan(rsi_vals)
    if valid.sum() < 10: return {"score": 0}
    p_chg = prices[-1] - prices[valid][0]
    r_chg = float(rsi_vals[valid][-1] - rsi_vals[valid][0])
    if p_chg * r_chg < 0: return {"score": 1 if p_chg > 0 else -1}
    return {"score": 0}


def volatility_regime_detection(high, low, close, period=20):
    """276: Volatility Regime."""
    from src.indicators.canonical_batch2 import atr
    try:
        a = atr(high, low, close, period)
        atr_pct = a.get("current_pct")
        if atr_pct is None: return {"regime": None}
        if atr_pct > 3: return {"regime": "high", "atr_pct": atr_pct}
        if atr_pct > 1.5: return {"regime": "medium", "atr_pct": atr_pct}
        return {"regime": "low", "atr_pct": atr_pct}
    except Exception:
        return {"regime": None}


def market_regime_classification(high, low, close):
    """277: Market Regime Classification."""
    from src.indicators.canonical_batch3 import adx
    try:
        a = adx(high, low, close)
        adx_val = a.get("current_adx") or 0
        if adx_val > 25: return {"regime": "trending"}
        if adx_val > 15: return {"regime": "weak_trend"}
        return {"regime": "ranging"}
    except Exception:
        return {"regime": None}


def adaptive_trend_score(close, period=20):
    """278: Adaptive Trend Score."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    # ratio of direction changes to total moves
    diffs = np.diff(c[-period:])
    up = int(np.sum(diffs > 0))
    down = int(np.sum(diffs < 0))
    total = up + down
    score = (up - down) / total if total > 0 else 0
    return {"score": score, "trend": "up" if score > 0.3 else "down" if score < -0.3 else "neutral"}


def composite_market_breadth(advances, declines, highs, lows):
    """279: Composite Market Breadth."""
    ad_ratio = advance_decline_ratio(advances, declines).get("value") or 1.0
    hl_index = high_low_index(highs, lows).get("value") or 0.0
    score = (ad_ratio - 1) * 0.5 + hl_index / 100 * 0.5
    return {"score": score, "ad_ratio": ad_ratio, "hl_index": hl_index}


def multi_indicator_consensus(close, high, low, volume):
    """280: Multi-Indicator Consensus."""
    votes = []
    votes.append(1 if macd_rsi_composite(close)["score"] > 1 else -1 if macd_rsi_composite(close)["score"] < 0 else 0)
    votes.append(1 if momentum_composite(close)["score"] > 1 else -1 if momentum_composite(close)["score"] < 1 else 0)
    votes.append(1 if volume_flow_composite(high, low, close, volume)["score"] > 1 else -1 if volume_flow_composite(high, low, close, volume)["score"] < 1 else 0)
    consensus = sum(votes) / len(votes) if votes else 0
    return {"consensus": consensus, "votes": votes,
            "signal": "buy" if consensus > 0.3 else "sell" if consensus < -0.3 else "hold"}
