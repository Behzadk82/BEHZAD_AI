"""Canonical 280 — Batch 20 (Money Flow 131-150)."""
import numpy as np

# Reference to batch4 for MFI(72), CMF(70), A/D(69) — reused as 132, 133, 134
from src.indicators.canonical_batch4 import (
    mfi as _mfi, cmf as _cmf, accumulation_distribution as _ad,
)


def smart_money_flow(high, low, close, volume, period=20):
    """131: Smart Money Flow (simplified — price/volume weighted)."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    smf = np.zeros(n)
    for i in range(n):
        hl = h[i] - l[i]
        if hl > 0:
            mfm = ((c[i] - l[i]) - (h[i] - c[i])) / hl
        else:
            mfm = 0.0
        smf[i] = mfm * v[i]
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        out[i] = float(np.sum(smf[i - period + 1:i + 1]))
    return {"smart_money_flow": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def mfi_132(high, low, close, volume, period=14):
    """132: Money Flow Index (cross-ref to 72)."""
    return _mfi(high, low, close, volume, period)


def cmf_133(high, low, close, volume, period=20):
    """133: Chaikin Money Flow (cross-ref to 70)."""
    return _cmf(high, low, close, volume, period)


def ad_line_134(high, low, close, volume):
    """134: Accumulation/Distribution (cross-ref to 69)."""
    return _ad(high, low, close, volume)


def obv_divergence(close, volume, period=5):
    """135: OBV Divergence — detect divergence between OBV and price."""
    c, v = [np.asarray(x, dtype=float) for x in (close, volume)]
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    obv = np.zeros(n)
    for i in range(1, n):
        if c[i] > c[i - 1]: obv[i] = obv[i - 1] + v[i]
        elif c[i] < c[i - 1]: obv[i] = obv[i - 1] - v[i]
        else: obv[i] = obv[i - 1]
    # divergence = sign((price_now - price_prev) * (obv_now - obv_prev))
    div = np.zeros(n)
    for i in range(period, n):
        p_chg = c[i] - c[i - period]
        o_chg = obv[i] - obv[i - period]
        if p_chg * o_chg < 0:
            div[i] = 1.0 if p_chg > 0 else -1.0  # bearish/bullish divergence
    return {"obv_divergence": div, "current": float(div[-1])}


def volume_delta(high, low, close, volume):
    """136: Volume Delta — buys - sells per bar (proxy via MFM)."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    if not (len(h) == len(l) == n == len(v)): raise ValueError("lengths")
    delta = np.zeros(n)
    for i in range(n):
        hl = h[i] - l[i]
        if hl > 0:
            mfm = ((c[i] - l[i]) - (h[i] - c[i])) / hl
            delta[i] = mfm * v[i]
        else:
            delta[i] = 0.0
    return {"volume_delta": delta, "current": float(delta[-1])}


def cvd(high, low, close, volume):
    """137: Cumulative Volume Delta."""
    vd = volume_delta(high, low, close, volume)["volume_delta"]
    cum = np.cumsum(vd)
    return {"cvd": cum, "current": float(cum[-1])}


def buying_pressure(high, low, close, volume):
    """138: Buying Pressure = (C - L) / (H - L) * V."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    out = np.zeros(n)
    for i in range(n):
        hl = h[i] - l[i]
        if hl > 0:
            out[i] = ((c[i] - l[i]) / hl) * v[i]
    return {"buying_pressure": out, "current": float(out[-1])}


def selling_pressure(high, low, close, volume):
    """139: Selling Pressure = (H - C) / (H - L) * V."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    out = np.zeros(n)
    for i in range(n):
        hl = h[i] - l[i]
        if hl > 0:
            out[i] = ((h[i] - c[i]) / hl) * v[i]
    return {"selling_pressure": out, "current": float(out[-1])}


def buy_sell_ratio(high, low, close, volume):
    """140: Buy/Sell Volume Ratio."""
    bp = buying_pressure(high, low, close, volume)["buying_pressure"]
    sp = selling_pressure(high, low, close, volume)["selling_pressure"]
    with np.errstate(divide='ignore', invalid='ignore'):
        out = np.where(sp > 0, bp / sp, np.inf)
    return {"buy_sell_ratio": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def net_money_flow(high, low, close, volume, period=20):
    """141: Net Money Flow = sum(buy - sell) over period."""
    bp = buying_pressure(high, low, close, volume)["buying_pressure"]
    sp = selling_pressure(high, low, close, volume)["selling_pressure"]
    net = bp - sp
    n = len(net)
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        out[i] = float(np.sum(net[i - period + 1:i + 1]))
    return {"net_money_flow": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def money_flow_oscillator(high, low, close, volume, fast=5, slow=20):
    """142: Money Flow Oscillator."""
    bp = buying_pressure(high, low, close, volume)["buying_pressure"]
    sp = selling_pressure(high, low, close, volume)["selling_pressure"]
    net = bp - sp
    n = len(net)
    if n < slow: raise ValueError(f"need {slow}")
    ef = np.zeros(n); es = np.zeros(n)
    for i in range(fast - 1, n):
        ef[i] = float(np.mean(net[i - fast + 1:i + 1])) if i >= fast - 1 else 0
    for i in range(slow - 1, n):
        es[i] = float(np.mean(net[i - slow + 1:i + 1])) if i >= slow - 1 else 0
    out = ef - es
    return {"money_flow_osc": out, "current": float(out[-1])}


def volume_imbalance(high, low, close, volume, period=20):
    """143: Volume Imbalance = (buy_vol - sell_vol) / total."""
    bp = buying_pressure(high, low, close, volume)["buying_pressure"]
    sp = selling_pressure(high, low, close, volume)["selling_pressure"]
    n = len(bp)
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        b = float(np.sum(bp[i - period + 1:i + 1]))
        s = float(np.sum(sp[i - period + 1:i + 1]))
        if b + s > 0:
            out[i] = (b - s) / (b + s)
    return {"volume_imbalance": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def price_volume_trend(close, volume):
    """144: Price Volume Trend (cross-ref to 75)."""
    from src.indicators.canonical_batch17 import vpt
    return vpt(close, volume)


def weis_wave_volume(close, volume, wave_size=5):
    """145: Weis Wave Volume (simplified — wave volume accumulation)."""
    c, v = [np.asarray(x, dtype=float) for x in (close, volume)]
    n = len(c)
    if n < 2: raise ValueError("need 2 bars")
    out = np.zeros(n)
    direction = 0
    wave_vol = 0.0
    for i in range(1, n):
        if c[i] > c[i - 1]:
            if direction < 0:
                wave_vol = 0.0
            direction = 1
        elif c[i] < c[i - 1]:
            if direction > 0:
                wave_vol = 0.0
            direction = -1
        wave_vol += v[i]
        out[i] = wave_vol
    return {"weis_wave": out, "current": float(out[-1])}


def effort_vs_result(high, low, close, volume, period=14):
    """146: Effort vs Result = volume / (price change)."""
    h, l, c, v = [np.asarray(x, dtype=float) for x in (high, low, close, volume)]
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    out = np.full(n, np.nan)
    for i in range(period, n):
        pr_chg = abs(c[i] - c[i - period])
        vol_sum = float(np.sum(v[i - period + 1:i + 1]))
        out[i] = vol_sum / pr_chg if pr_chg > 0 else 0
    return {"effort_result": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def relative_volume_strength(close, volume, period=20):
    """147: Relative Volume Strength."""
    c, v = [np.asarray(x, dtype=float) for x in (close, volume)]
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        avg_v = float(np.mean(v[i - period + 1:i + 1]))
        if avg_v > 0:
            out[i] = v[i] / avg_v * (abs(c[i] - c[i - 1]) if i > 0 else 0)
    return {"rel_vol_strength": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def volume_climax(volume, period=20, threshold=2.0):
    """148: Volume Climax — volume > threshold * avg."""
    v = np.asarray(volume, dtype=float)
    n = len(v)
    if n < period: raise ValueError(f"need {period}")
    out = np.zeros(n)
    for i in range(period - 1, n):
        avg = float(np.mean(v[i - period + 1:i + 1]))
        if avg > 0 and v[i] > threshold * avg:
            out[i] = 1.0
    return {"climax": out, "current": float(out[-1])}


def up_down_volume_ratio(close, volume):
    """149: Up/Down Volume Ratio."""
    c, v = [np.asarray(x, dtype=float) for x in (close, volume)]
    n = len(c)
    if n < 2: raise ValueError("need 2 bars")
    up_vol = np.zeros(n); down_vol = np.zeros(n)
    for i in range(1, n):
        if c[i] > c[i - 1]: up_vol[i] = v[i]
        elif c[i] < c[i - 1]: down_vol[i] = v[i]
    up_sum = np.cumsum(up_vol); down_sum = np.cumsum(down_vol)
    with np.errstate(divide='ignore', invalid='ignore'):
        out = np.where(down_sum > 0, up_sum / down_sum, np.inf)
    return {"up_down_ratio": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def large_trade_volume_ratio(volume, threshold=2.0, period=20):
    """150: Large Trade Volume Ratio — proxy: big volume bars / total."""
    v = np.asarray(volume, dtype=float)
    n = len(v)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = v[i - period + 1:i + 1]
        avg = float(np.mean(w))
        if avg > 0:
            big = float(np.sum(w[w > threshold * avg]))
            total = float(np.sum(w))
            out[i] = big / total if total > 0 else 0
    return {"large_trade_ratio": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}
