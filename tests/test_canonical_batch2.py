"""Tests for canonical 280 batch 2 (RSI, Stochastic, MACD, Bollinger, ATR)."""
import numpy as np
import pytest
from src.indicators.canonical_batch2 import (
    rsi, rsi_multi_period, stochastic, macd, bollinger, atr,
)


def _uptrend(n=60):
    return list(range(100, 100 + n))


def _downtrend(n=60):
    return list(range(200, 200 - n, -1))


def _oscillating(n=80):
    return [100 + 5 * np.sin(i / 3) for i in range(n)]


def test_rsi_uptrend_high():
    c = _uptrend()
    r = rsi(c, 14)
    assert r["current"] > 70


def test_rsi_downtrend_low():
    c = _downtrend()
    r = rsi(c, 14)
    assert r["current"] < 30


def test_rsi_has_all_fields():
    c = _oscillating()
    r = rsi(c, 14)
    for f in ["rsi", "current", "prev", "delta", "delta_pct",
              "window_mean", "window_max", "window_min",
              "dist_30", "dist_50", "dist_70",
              "overbought", "oversold",
              "cross_50", "cross_30", "cross_70",
              "momentum_slope", "divergences"]:
        assert f in r


def test_rsi_multi_period():
    c = _oscillating(120)
    r = rsi_multi_period(c, (9, 12, 14, 24))
    for p in (9, 12, 14, 24):
        assert f"rsi_{p}" in r
        assert "current" in r[f"rsi_{p}"]


def test_stochastic_uptrend():
    h = [i + 1 for i in range(60)]
    l = [i for i in range(60)]
    c = [i + 0.5 for i in range(60)]
    r = stochastic(h, l, c, k=14, smooth_k=3, d=3)
    assert r["current_k"] is not None
    assert r["current_k"] > 70


def test_macd_uptrend():
    # داده رشد شتاب‌دار: EMA fast از EMA slow جلو بزند
    c = [100 + (i ** 1.5) for i in range(80)]
    r = macd(c, 12, 26, 9)
    assert r["current_macd"] is not None
    assert r["current_signal"] is not None
    assert r["current_hist"] is not None
    assert r["current_macd"] > 0


def test_macd_flat_series_zero():
    c = [100.0] * 60
    r = macd(c, 12, 26, 9)
    assert r["current_macd"] is not None
    assert abs(r["current_macd"]) < 1e-9
    assert r["current_hist"] is not None
    assert abs(r["current_hist"]) < 1e-9
    assert r["bullish_cross"] is False


def test_macd_flat_series_zero():
    # داده کاملاً صاف → MACD ≈ 0، hist ≈ 0، cross False
    c = [100.0] * 60
    r = macd(c, 12, 26, 9)
    assert r["current_macd"] is not None
    assert abs(r["current_macd"]) < 1e-9
    assert abs(r["current_hist"]) < 1e-9
    assert r["bullish_cross"] is False


def test_bollinger_has_fields():
    c = _oscillating(60)
    r = bollinger(c, 20, 2.0)
    assert r["current_upper"] > r["current_middle"] > r["current_lower"]
    assert r["current_pct_b"] is not None


def test_atr_positive():
    h = [105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120]
    l = [100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115]
    c = [102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117]
    r = atr(h, l, c, 14)
    assert r["current"] > 0


def test_insufficient_data_raises():
    with pytest.raises(ValueError):
        rsi([100, 101, 102], 14)


def test_macd_histogram_uptrend():
    from src.indicators.canonical_batch2 import macd_histogram
    c = [100 + (i ** 1.5) for i in range(80)]
    r = macd_histogram(c, 12, 26, 9)
    assert r["current"] is not None
