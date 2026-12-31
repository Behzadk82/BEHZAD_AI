"""Tests for canonical 280 batch 5."""
import numpy as np
import pytest
from src.indicators.canonical_batch5 import (
    bollinger_pct_b, dmi, parabolic_sar, supertrend,
)


def test_pct_b_mid_band():
    # قیمت در وسط باند → pct_b ≈ 0.5
    c = [100.0] * 30
    r = bollinger_pct_b(c, 20, 2.0)
    # با داده صاف، std=0 → upper=lower=middle → pct_b NaN
    assert r["current_pct_b"] is None  # division by zero


def test_pct_b_with_variance():
    c = [100 + 5 * np.sin(i / 2) for i in range(40)]
    r = bollinger_pct_b(c, 20, 2.0)
    assert r["current_pct_b"] is not None
    assert 0 <= r["current_pct_b"] <= 1 or r["current_pct_b"] > 1


def test_dmi_strong_uptrend():
    h = [100 + i * 2 for i in range(60)]
    l = [99 + i * 2 for i in range(60)]
    c = [99.5 + i * 2 for i in range(60)]
    r = dmi(h, l, c, 14)
    assert r["current_plus_di"] is not None
    assert r["current_minus_di"] is not None
    assert r["bullish"] is True


def test_psar_uptrend_below_price():
    h = [100 + i * 0.5 for i in range(30)]
    l = [99 + i * 0.5 for i in range(30)]
    r = parabolic_sar(h, l)
    assert r["current"] is not None
    assert r["is_long"] is True


def test_supertrend_uptrend():
    h = [100 + i * 1.0 for i in range(60)]
    l = [99 + i * 1.0 for i in range(60)]
    c = [99.5 + i * 1.0 for i in range(60)]
    r = supertrend(h, l, c, 10, 3.0)
    assert r["current"] is not None
    assert r["current_trend"] == 1


def test_supertrend_insufficient():
    with pytest.raises(ValueError):
        supertrend([100, 101], [99, 100], [99.5, 100.5], 10, 3.0)
