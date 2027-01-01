"""Canonical 280 — Batch 22 (Statistical 171-195) — remaining 20."""
import numpy as np

# Reuse from batch8
from src.indicators.canonical_batch8 import (
    linear_regression, beta as _beta, z_score as _z_score,
    skewness as _skewness, kurtosis as _kurtosis,
)


def linear_regression_171(close, period=20):
    """171: Linear Regression (cross-ref to batch8)."""
    return linear_regression(close, period)


def correlation_coefficient(close_a, close_b, period=20):
    """172: Correlation Coefficient."""
    a, b = np.asarray(close_a, dtype=float), np.asarray(close_b, dtype=float)
    n = len(a)
    if len(b) != n: raise ValueError("lengths mismatch")
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        wa = a[i - period + 1:i + 1]; wb = b[i - period + 1:i + 1]
        if np.std(wa) > 0 and np.std(wb) > 0:
            out[i] = float(np.corrcoef(wa, wb)[0, 1])
    return {"correlation": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def beta_173(asset_returns, market_returns, period=60):
    """173: Beta (cross-ref to batch8)."""
    return _beta(asset_returns, market_returns, period)


def alpha(asset_returns, market_returns, risk_free=0.0, period=60):
    """174: Alpha (Jensen's alpha)."""
    a, m = np.asarray(asset_returns, dtype=float), np.asarray(market_returns, dtype=float)
    n = len(a)
    if len(m) != n: raise ValueError("lengths")
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        wa = a[i - period + 1:i + 1]; wm = m[i - period + 1:i + 1]
        beta = float(np.cov(wa, wm, ddof=1)[0, 1] / np.var(wm, ddof=1)) if np.var(wm, ddof=1) > 0 else 0
        out[i] = float(np.mean(wa) - risk_free - beta * (np.mean(wm) - risk_free))
    return {"alpha": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def r_squared(close_a, close_b, period=20):
    """175: R-Squared."""
    cc = correlation_coefficient(close_a, close_b, period)["correlation"]
    rsq = cc ** 2
    return {"r_squared": rsq, "current": float(rsq[-1]) if not np.isnan(rsq[-1]) else None}


def z_score_176(close, period=20):
    """176: Z-Score (cross-ref to batch8)."""
    return _z_score(close, period)


def rolling_mean(close, period=20):
    """177: Rolling Mean."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        out[i] = float(np.mean(c[i - period + 1:i + 1]))
    return {"rolling_mean": out, "current": float(out[-1])}


def rolling_std(close, period=20):
    """178: Rolling Standard Deviation."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        out[i] = float(np.std(c[i - period + 1:i + 1], ddof=0))
    return {"rolling_std": out, "current": float(out[-1])}


def percentile_rank(close, period=20):
    """179: Percentile Rank."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = c[i - period + 1:i + 1]
        out[i] = 100.0 * float(np.sum(w < c[i])) / period
    return {"percentile_rank": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def quantile_indicator(close, period=20, q=0.5):
    """180: Quantile Indicator."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        out[i] = float(np.quantile(c[i - period + 1:i + 1], q))
    return {"quantile": out, "current": float(out[-1])}


def skewness_181(close, period=20):
    """181: Skewness (cross-ref to batch8)."""
    return _skewness(close, period)


def kurtosis_182(close, period=20):
    """182: Kurtosis (cross-ref to batch8)."""
    return _kurtosis(close, period)


def hurst_exponent(close, min_window=10, max_window=100):
    """183: Hurst Exponent — R/S analysis."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < max_window: raise ValueError(f"need {max_window}")
    # log returns
    rets = np.diff(np.log(c + 1e-12))
    n_r = len(rets)
    lags = np.unique(np.logspace(np.log10(min_window), np.log10(min(n_r // 2, max_window)), 8).astype(int))
    lags = lags[lags >= 5]
    if len(lags) < 3: raise ValueError("not enough scale")
    rs_vals = []
    for lag in lags:
        chunks = n_r // lag
        if chunks < 2: continue
        means = []
        for j in range(chunks):
            chunk = rets[j * lag:(j + 1) * lag]
            m = float(np.mean(chunk))
            s = float(np.std(chunk, ddof=1))
            if s > 0:
                cumdev = np.cumsum(chunk - m)
                R = float(np.max(cumdev) - np.min(cumdev))
                means.append(R / s)
        if means:
            rs_vals.append(np.log(np.mean(means)))
    if len(rs_vals) < 3:
        return {"hurst": None}
    slope = float(np.polyfit(np.log(lags[:len(rs_vals)]), rs_vals, 1)[0])
    return {"hurst": slope}


def entropy(close, period=20, bins=10):
    """184: Entropy."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = c[i - period + 1:i + 1]
        hist, _ = np.histogram(w, bins=bins)
        p = hist / hist.sum() if hist.sum() > 0 else hist
        p = p[p > 0]
        out[i] = float(-np.sum(p * np.log2(p)))
    return {"entropy": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def fractal_dimension(close, period=20):
    """185: Fractal Dimension (from Hurst)."""
    try:
        h = hurst_exponent(close, 10, max(period, 100))
    except Exception:
        return {"fractal_dim": None}
    if h.get("hurst") is None: return {"fractal_dim": None}
    return {"fractal_dim": 2.0 - h["hurst"]}


def autocorrelation(close, period=20, lag=1):
    """186: Autocorrelation."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + lag: raise ValueError(f"need {period + lag}")
    out = np.full(n, np.nan)
    for i in range(period + lag - 1, n):
        w = c[i - period + 1:i + 1]
        if len(w) > lag and np.std(w) > 0:
            a = w[:-lag]; b = w[lag:]
            if np.std(a) > 0 and np.std(b) > 0:
                out[i] = float(np.corrcoef(a, b)[0, 1])
    return {"autocorr": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def cross_correlation(close_a, close_b, period=20, max_lag=5):
    """187: Cross-Correlation at best lag."""
    a, b = np.asarray(close_a, dtype=float), np.asarray(close_b, dtype=float)
    n = len(a)
    if n < period + max_lag: raise ValueError("need more data")
    best_corr = 0; best_lag = 0
    w = slice(-period, None)
    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            xa = a[-period - lag:len(a) - lag] if lag > 0 else a[-period:]
            xb = b[-period:]
        else:
            xa = a[-period:]
            xb = b[-period - abs(lag):len(b) - abs(lag)]
        if len(xa) == len(xb) == period and np.std(xa) > 0 and np.std(xb) > 0:
            cc = float(np.corrcoef(xa, xb)[0, 1])
            if abs(cc) > abs(best_corr):
                best_corr = cc; best_lag = lag
    return {"best_correlation": best_corr, "best_lag": best_lag}


def rolling_volatility(close, period=20, annualization=252):
    """188: Rolling Volatility (annualized)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    rets = np.diff(np.log(c + 1e-12))
    out = np.full(n, np.nan)
    for i in range(period, n):
        w = rets[i - period:i]
        out[i] = float(np.std(w, ddof=0) * np.sqrt(annualization))
    return {"rolling_vol": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def rolling_sharpe(close, period=60, risk_free=0.0):
    """189: Rolling Sharpe Ratio."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    rets = np.diff(c) / c[:-1]
    out = np.full(n, np.nan)
    for i in range(period, n):
        w = rets[i - period:i]
        std = float(np.std(w, ddof=1))
        if std > 0:
            out[i] = float((np.mean(w) - risk_free) / std * np.sqrt(252))
    return {"rolling_sharpe": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def drawdown(close):
    """190: Drawdown series."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    out = np.zeros(n)
    peak = c[0]
    for i in range(n):
        if c[i] > peak: peak = c[i]
        out[i] = (c[i] - peak) / peak * 100 if peak > 0 else 0
    return {"drawdown": out, "current": float(out[-1])}


def max_drawdown(close, period=252):
    """191: Maximum Drawdown."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period: raise ValueError(f"need {period}")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = c[i - period + 1:i + 1]
        peak = np.maximum.accumulate(w)
        dd = (w - peak) / peak
        out[i] = float(np.min(dd)) * 100
    return {"max_dd": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def calmar_ratio(close, period=252):
    """192: Calmar Ratio = Annualized Return / |Max DD|."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    ann_ret = float((c[-1] / c[-period - 1]) ** (252 / period) - 1) * 100
    mdd = max_drawdown(close, period)["current"]
    if mdd is None or mdd == 0: return {"calmar": None}
    return {"calmar": ann_ret / abs(mdd)}


def information_ratio(close, benchmark_close, period=60):
    """193: Information Ratio."""
    a, b = np.asarray(close, dtype=float), np.asarray(benchmark_close, dtype=float)
    n = len(a)
    if len(b) != n: raise ValueError("lengths")
    if n < period + 1: raise ValueError(f"need {period + 1}")
    ra = np.diff(a) / a[:-1]
    rb = np.diff(b) / b[:-1]
    active = ra - rb
    out = np.full(n, np.nan)
    for i in range(period, n):
        w = active[i - period:i]
        std = float(np.std(w, ddof=1))
        if std > 0:
            out[i] = float(np.mean(w) / std * np.sqrt(252))
    return {"info_ratio": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def sortino_ratio(close, period=60, risk_free=0.0):
    """194: Sortino Ratio."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period + 1: raise ValueError(f"need {period + 1}")
    rets = np.diff(c) / c[:-1]
    out = np.full(n, np.nan)
    for i in range(period, n):
        w = rets[i - period:i]
        downside = w[w < risk_free]
        if len(downside) > 0:
            dd = float(np.sqrt(np.mean((downside - risk_free) ** 2)))
            if dd > 0:
                out[i] = float((np.mean(w) - risk_free) / dd * np.sqrt(252))
    return {"sortino": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def rolling_beta(asset_returns, market_returns, period=60):
    """195: Rolling Beta (cross-ref to batch8)."""
    return _beta(asset_returns, market_returns, period)
