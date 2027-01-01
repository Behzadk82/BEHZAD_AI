"""Canonical 280 — Batch 2: RSI کامل (شناسه 36).

خروجی کامل RSI مطابق درخواست کاربر:
- مقدار لحظه‌ای، کندل قبلی، تغییر عددی، درصد تغییر
- میانگین/بیشترین/کمترین در پنجره
- فاصله از 30/50/70
- اشباع خرید/فروش
- عبور از سطوح
- واگرایی معمولی (مثبت/منفی) + مخفی (مثبت/منفی)
- قدرت مومنتوم
- خروجی چنددوره‌ای (9/12/14/24)
"""
import numpy as np


def _wilder_rma(values, period):
    """Wilder's RMA."""
    out = np.full(len(values), np.nan)
    if len(values) < period:
        return out
    initial = np.nanmean(values[:period])
    out[period - 1] = initial
    for i in range(period, len(values)):
        if np.isnan(values[i]):
            out[i] = out[i - 1]
        else:
            out[i] = (out[i - 1] * (period - 1) + values[i]) / period
    return out


def _detect_divergence(price, indicator, lookback=5, pivot_window=5):
    """تشخیص واگرایی معمولی/مخفی (مثبت/منفی)."""
    n = len(price)
    regular_bull, regular_bear = [], []
    hidden_bull, hidden_bear = [], []
    # Find local extrema
    pivots_high = []
    pivots_low = []
    for i in range(pivot_window, n - pivot_window):
        if np.isnan(price[i]) or np.isnan(indicator[i]): continue
        wh = price[i - pivot_window:i + pivot_window + 1]
        wl = price[i - pivot_window:i + pivot_window + 1]
        if price[i] == np.nanmax(wh):
            pivots_high.append(i)
        if price[i] == np.nanmin(wl):
            pivots_low.append(i)
    # Compare consecutive pivots
    for k in range(1, len(pivots_high)):
        i, j = pivots_high[k - 1], pivots_high[k]
        if j - i > 100: continue
        if np.isnan(indicator[i]) or np.isnan(indicator[j]): continue
        if price[j] > price[i] and indicator[j] < indicator[i]:
            regular_bear.append((i, j))
        if price[j] < price[i] and indicator[j] > indicator[i]:
            hidden_bear.append((i, j))
    for k in range(1, len(pivots_low)):
        i, j = pivots_low[k - 1], pivots_low[k]
        if j - i > 100: continue
        if np.isnan(indicator[i]) or np.isnan(indicator[j]): continue
        if price[j] < price[i] and indicator[j] > indicator[i]:
            regular_bull.append((i, j))
        if price[j] > price[i] and indicator[j] < indicator[i]:
            hidden_bull.append((i, j))
    return {
        "regular_bull": regular_bull,
        "regular_bear": regular_bear,
        "hidden_bull": hidden_bull,
        "hidden_bear": hidden_bear,
    }


def rsi(close, period=14):
    """شناسه 36 — RSI با خروجی کامل."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1:
        raise ValueError(f"need at least {period + 1} bars, got {n}")
    delta = np.diff(c, prepend=np.nan)
    gains = np.where(delta > 0, delta, 0.0)
    losses = np.where(delta < 0, -delta, 0.0)
    gains[0] = np.nan
    losses[0] = np.nan
    avg_gain = _wilder_rma(np.nan_to_num(gains, nan=0.0), period)
    avg_loss = _wilder_rma(np.nan_to_num(losses, nan=0.0), period)
    # Mask initial warm-up
    avg_gain[:period] = np.nan
    avg_loss[:period] = np.nan
    with np.errstate(divide='ignore', invalid='ignore'):
        rs = np.where(avg_loss > 0, avg_gain / np.where(avg_loss > 0, avg_loss, 1.0), np.inf)
        rsi_values = 100.0 - 100.0 / (1.0 + rs)
    rsi_values = np.where(np.isnan(avg_gain), np.nan, rsi_values)
    rsi_values = np.where(avg_loss == 0, 100.0, rsi_values)
    # Return comprehensive dict
    return _rsi_full_outputs(c, rsi_values, period)


def _rsi_full_outputs(close, rsi_values, period):
    n = len(rsi_values)
    last = rsi_values[-1] if n > 0 else np.nan
    prev = rsi_values[-2] if n > 1 else np.nan
    delta_val = last - prev if not np.isnan(last) and not np.isnan(prev) else np.nan
    delta_pct = (delta_val / prev * 100.0) if (not np.isnan(prev) and prev != 0) else np.nan
    window = rsi_values[-period:] if n >= period else rsi_values
    w = window[~np.isnan(window)]
    mean_w = float(np.mean(w)) if len(w) > 0 else np.nan
    max_w = float(np.max(w)) if len(w) > 0 else np.nan
    min_w = float(np.min(w)) if len(w) > 0 else np.nan
    dist_30 = last - 30.0 if not np.isnan(last) else np.nan
    dist_50 = last - 50.0 if not np.isnan(last) else np.nan
    dist_70 = last - 70.0 if not np.isnan(last) else np.nan
    overbought = bool(last >= 70.0) if not np.isnan(last) else False
    oversold = bool(last <= 30.0) if not np.isnan(last) else False
    cross_50 = False
    cross_30 = False
    cross_70 = False
    if n >= 2 and not np.isnan(last) and not np.isnan(prev):
        cross_50 = (prev < 50 <= last) or (prev > 50 >= last)
        cross_30 = (prev < 30 <= last) or (prev > 30 >= last)
        cross_70 = (prev < 70 <= last) or (prev > 70 >= last)
    # Divergence
    div = _detect_divergence(close, rsi_values)
    # Momentum strength: slope of RSI over last 5 bars
    if n >= 5:
        valid = rsi_values[-5:][~np.isnan(rsi_values[-5:])]
        if len(valid) >= 2:
            slope = float(np.polyfit(np.arange(len(valid)), valid, 1)[0])
        else:
            slope = np.nan
    else:
        slope = np.nan
    return {
        "rsi": rsi_values,
        "current": float(last) if not np.isnan(last) else None,
        "prev": float(prev) if not np.isnan(prev) else None,
        "delta": float(delta_val) if not np.isnan(delta_val) else None,
        "delta_pct": float(delta_pct) if not np.isnan(delta_pct) else None,
        "window_mean": mean_w if not np.isnan(mean_w) else None,
        "window_max": max_w if not np.isnan(max_w) else None,
        "window_min": min_w if not np.isnan(min_w) else None,
        "dist_30": float(dist_30) if not np.isnan(dist_30) else None,
        "dist_50": float(dist_50) if not np.isnan(dist_50) else None,
        "dist_70": float(dist_70) if not np.isnan(dist_70) else None,
        "overbought": overbought,
        "oversold": oversold,
        "cross_50": cross_50,
        "cross_30": cross_30,
        "cross_70": cross_70,
        "momentum_slope": slope if not np.isnan(slope) else None,
        "divergences": div,
    }


def rsi_multi_period(close, periods=(9, 12, 14, 24)):
    """خروجی چنددوره‌ای — هر Period مستقل."""
    return {f"rsi_{p}": rsi(close, period=p) for p in periods}


def stochastic(high, low, close, k=14, smooth_k=3, d=3):
    """شناسه 37 — Stochastic Oscillator."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < k:
        raise ValueError(f"need {k} bars")
    raw_k = np.full(n, np.nan)
    for i in range(k - 1, n):
        hh = np.nanmax(h[i - k + 1:i + 1])
        ll = np.nanmin(l[i - k + 1:i + 1])
        if hh - ll > 0:
            raw_k[i] = 100.0 * (c[i] - ll) / (hh - ll)
    # Slow %K
    slow_k = np.full(n, np.nan)
    for i in range(k + smooth_k - 2, n):
        window = raw_k[i - smooth_k + 1:i + 1]
        if not np.all(np.isnan(window)):
            slow_k[i] = np.nanmean(window)
    # %D
    d_line = np.full(n, np.nan)
    for i in range(k + smooth_k + d - 3, n):
        window = slow_k[i - d + 1:i + 1]
        if not np.all(np.isnan(window)):
            d_line[i] = np.nanmean(window)
    return {
        "raw_k": raw_k,
        "slow_k": slow_k,
        "d": d_line,
        "current_k": float(slow_k[-1]) if not np.isnan(slow_k[-1]) else None,
        "current_d": float(d_line[-1]) if not np.isnan(d_line[-1]) else None,
        "overbought": bool(slow_k[-1] >= 80) if not np.isnan(slow_k[-1]) else False,
        "oversold": bool(slow_k[-1] <= 20) if not np.isnan(slow_k[-1]) else False,
    }


def macd(close, fast=12, slow=26, signal=9):
    """شناسه 13 — MACD."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < slow + signal:
        raise ValueError(f"need {slow + signal} bars")

    def ema(x, period):
        out = np.full(len(x), np.nan)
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
            if not np.isnan(x[i]):
                prev = out[i - 1]
                out[i] = x[i] if np.isnan(prev) else alpha * x[i] + (1 - alpha) * prev
        return out

    ema_fast = ema(c, fast)
    ema_slow = ema(c, slow)
    macd_line = ema_fast - ema_slow
    signal_line = ema(macd_line, signal)
    histogram = macd_line - signal_line

    last_m = float(macd_line[-1]) if not np.isnan(macd_line[-1]) else None
    last_s = float(signal_line[-1]) if not np.isnan(signal_line[-1]) else None
    last_h = float(histogram[-1]) if not np.isnan(histogram[-1]) else None
    bullish = bool(last_m > last_s) if (last_m is not None and last_s is not None) else False

    return {
        "macd": macd_line,
        "signal": signal_line,
        "histogram": histogram,
        "current_macd": last_m,
        "current_signal": last_s,
        "current_hist": last_h,
        "bullish_cross": bullish,
    }

def bollinger(close, length=20, multiplier=2.0):
    """شناسه 91 — Bollinger Bands."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < length:
        raise ValueError(f"need {length} bars")
    mid = np.full(n, np.nan)
    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    bandwidth = np.full(n, np.nan)
    pct_b = np.full(n, np.nan)
    for i in range(length - 1, n):
        w = c[i - length + 1:i + 1]
        m = np.nanmean(w)
        s = np.nanstd(w, ddof=0)
        mid[i] = m
        upper[i] = m + multiplier * s
        lower[i] = m - multiplier * s
        if m != 0:
            bandwidth[i] = (upper[i] - lower[i]) / m
        if upper[i] - lower[i] != 0:
            pct_b[i] = (c[i] - lower[i]) / (upper[i] - lower[i])
    return {
        "middle": mid,
        "upper": upper,
        "lower": lower,
        "bandwidth": bandwidth,
        "pct_b": pct_b,
        "current_middle": float(mid[-1]) if not np.isnan(mid[-1]) else None,
        "current_upper": float(upper[-1]) if not np.isnan(upper[-1]) else None,
        "current_lower": float(lower[-1]) if not np.isnan(lower[-1]) else None,
        "current_pct_b": float(pct_b[-1]) if not np.isnan(pct_b[-1]) else None,
        "squeeze": bool(bandwidth[-1] < 0.05) if not np.isnan(bandwidth[-1]) else False,
    }


def atr(high, low, close, period=14):
    """شناسه 94 — ATR."""
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(h)
    if n < period + 1:
        raise ValueError(f"need {period + 1} bars")
    tr = np.full(n, np.nan)
    tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr_vals = _wilder_rma(tr, period)
    atr_vals[:period] = np.nan
    atr_pct = atr_vals / c * 100.0
    return {
        "atr": atr_vals,
        "tr": tr,
        "atr_pct": atr_pct,
        "current": float(atr_vals[-1]) if not np.isnan(atr_vals[-1]) else None,
        "current_pct": float(atr_pct[-1]) if not np.isnan(atr_pct[-1]) else None,
    }


def macd_histogram(close, fast=12, slow=26, signal=9):
    """14: MACD Histogram — independent output."""
    r = macd(close, fast, slow, signal)
    return {
        "macd_histogram": r["histogram"],
        "current": r["current_hist"],
        "signal": r["current_signal"],
        "bullish": r["bullish_cross"],
    }
