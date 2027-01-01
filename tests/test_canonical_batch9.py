import pytest
from src.indicators.canonical_batch9 import smma, alma, zlema, mcginley_dynamic, adxr


def test_smma_uptrend():
    c = list(range(100, 160))
    r = smma(c, 20)
    assert r["current"] is not None
    assert r["current"] > 130


def test_alma_uptrend():
    c = list(range(100, 160))
    r = alma(c, 20, 0.85, 6.0)
    assert r["current"] is not None


def test_zlema_uptrend():
    c = list(range(100, 180))
    r = zlema(c, 20)
    assert r["current"] is not None


def test_mcginley_uptrend():
    c = list(range(100, 160))
    r = mcginley_dynamic(c, 14)
    assert r["current"] is not None


def test_adxr_strong_trend():
    n = 200
    h = [100 + i * 2 for i in range(n)]
    l = [99 + i * 2 for i in range(n)]
    c = [99.5 + i * 2 for i in range(n)]
    r = adxr(h, l, c, 14)
    assert r["current"] is not None
