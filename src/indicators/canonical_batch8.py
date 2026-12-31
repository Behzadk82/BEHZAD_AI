"""Canonical 280 — Batch 8: Linear Regression, Beta, Z-Score, Skewness, Kurtosis."""
import numpy as np


def linear_regression(close, period=20):
    """171: Linear regression (slope + intercept + endpoint value)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    x = np.arange(period, dtype=float)
    slope_out = np.full(n, np.nan)
    intercept_out = np.full(n, np.nan)
    endpoint_out = np.full(n, np.nan)
    for i in range(period - 1, n):
        y = c[i - period + 1:i + 1]
        slope, intercept = np.polyfit(x, y, 1)
        slope_out[i] = float(slope)
        intercept_out[i] = float(intercept)
        endpoint_out[i] = float(slope * (period - 1) + intercept)  # value at right edge
    return {
        "slope": slope_out,
        "intercept": intercept_out,
        "endpoint": endpoint_out,
        "current_slope": float(slope_out[-1]) if not np.isnan(slope_out[-1]) else None,
        "current_endpoint": float(endpoint_out[-1]) if not np.isnan(endpoint_out[-1]) else None,
    }


def beta(asset_returns, market_returns, period=60):
    """173: Beta = Cov(r_a, r_m) / Var(r_m)."""
    a = np.asarray(asset_returns, dtype=float)
    m = np.asarray(market_returns, dtype=float)
    n = len(a)
    if len(m) != n:
        raise ValueError("length mismatch")
    if n < period:
        raise ValueError(f"need {period} bars")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        ra = a[i - period + 1:i + 1]
        rm = m[i - period + 1:i + 1]
        var_m = float(np.var(rm, ddof=1))
        if var_m > 0:
            cov = float(np.cov(ra, rm, ddof=1)[0, 1])
            out[i] = cov / var_m
    return {"beta": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def z_score(close, period=20):
    """176: Z-Score = (x - mean) / std."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = c[i - period + 1:i + 1]
        mu = float(np.mean(w))
        sigma = float(np.std(w, ddof=0))
        if sigma > 0:
            out[i] = (c[i] - mu) / sigma
    last = float(out[-1]) if not np.isnan(out[-1]) else None
    return {
        "z_score": out,
        "current": last,
        "extreme_high": bool(last > 2) if last is not None else False,
        "extreme_low": bool(last < -2) if last is not None else False,
    }


def skewness(close, period=20):
    """181: Rolling Skewness."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = c[i - period + 1:i + 1]
        mu = float(np.mean(w))
        sigma = float(np.std(w, ddof=0))
        if sigma > 0:
            out[i] = float(np.mean(((w - mu) / sigma) ** 3))
    return {"skewness": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}


def kurtosis(close, period=20):
    """182: Rolling Kurtosis (excess kurtosis)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    if n < period:
        raise ValueError(f"need {period} bars")
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = c[i - period + 1:i + 1]
        mu = float(np.mean(w))
        sigma = float(np.std(w, ddof=0))
        if sigma > 0:
            out[i] = float(np.mean(((w - mu) / sigma) ** 4) - 3.0)
    return {"kurtosis": out, "current": float(out[-1]) if not np.isnan(out[-1]) else None}
