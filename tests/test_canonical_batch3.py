"""Tests for canonical 280 batch 3."""
import numpy as np
import pytest
from src.indicators.canonical_batch3 import cci, williams_r, roc, momentum, adx


def test_cci_uptrend_high():
    n = 40
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    r = cci(h, l, c, 20)
    assert r["current"] is not None
    assert r["current"] > 0  # قیمت در روند صعودی → CCI بالا


def test_williams_r_uptrend():
    n = 40
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    r = williams_r(h, l, c, 14)
    assert r["current"] is not None
    assert r["current"] > -20


def test_roc_constant_growth():
    c = [100 * (1.05 ** i) for i in range(30)]
    r = roc(c, 12)
    assert r["current"] is not None
    assert abs(r["current"] - (1.05**12 - 1) * 100) < 0.01


def test_momentum_uptrend():
    c = list(range(100, 140))
    r = momentum(c, 10)
    assert r["current"] == 10.0


def test_adx_strong_trend():
    # داده بلند (۱۰۰ بار) تا warmup کامل شود
    n = 100
    h = [100 + i * 2 for i in range(n)]
    l = [99 + i * 2 for i in range(n)]
    c = [99.5 + i * 2 for i in range(n)]
    r = adx(h, l, c, 14)
    assert r["current_adx"] is not None, "ADX بعد از ۱۰۰ بار باید مقدار داشته باشد"
    assert r["current_plus_di"] is not None
    assert r["current_minus_di"] is not None
    assert r["current_plus_di"] > r["current_minus_di"]
    assert r["current_adx"] > 25


def test_adx_insufficient_data():
    with pytest.raises(ValueError):
        adx([100, 101], [99, 100], [99.5, 100.5], 14)
