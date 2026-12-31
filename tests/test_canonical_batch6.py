"""Tests for canonical 280 batch 6."""
import numpy as np
import pytest
from src.indicators.canonical_batch6 import sma, ema, wma, hma, kama


def test_sma_basic():
    c = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    r = sma(c, 5)
    assert abs(r["current"] - 8.0) < 1e-9  # (6+7+8+9+10)/5 = 8


def test_ema_uptrend():
    c = list(range(1, 51))
    r = ema(c, 10)
    assert r["current"] is not None
    assert r["current"] > 40  # EMA در روند صعودی نزدیک قیمت


def test_wma_weights():
    c = [1, 2, 3, 4, 5]
    r = wma(c, 5)
    # (1*1 + 2*2 + 3*3 + 4*4 + 5*5) / (1+2+3+4+5) = 55/15 = 3.6667
    assert abs(r["current"] - 55 / 15) < 1e-9


def test_hma_returns_value():
    c = list(range(1, 51))
    r = hma(c, 16)
    assert r["current"] is not None


def test_kama_returns_value():
    c = list(range(1, 51))
    r = kama(c, 10, 2, 30)
    assert r["current"] is not None


def test_sma_insufficient():
    with pytest.raises(ValueError):
        sma([1, 2, 3], 5)
