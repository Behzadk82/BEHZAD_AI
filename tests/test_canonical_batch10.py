import pytest
from src.indicators.canonical_batch10 import alligator, gator_oscillator, ma_ribbon, gmma


def test_alligator_uptrend():
    c = list(range(100, 200))
    r = alligator(c, 13, 8, 5)
    assert r["current_jaw"] is not None


def test_gator():
    c = list(range(100, 200))
    r = gator_oscillator(c, 13, 8, 5)
    assert r["current_upper"] is not None


def test_ribbon():
    c = list(range(100, 300))  # 200 bars
    r = ma_ribbon(c, (20, 50, 100, 200))
    assert r["current_sma_20"] is not None
    assert r["current_sma_200"] is not None


def test_gmma():
    c = list(range(100, 200))  # 100 bars
    r = gmma(c)
    assert "ema_3" in r
    assert "ema_60" in r
    assert isinstance(r["compression"], bool)
