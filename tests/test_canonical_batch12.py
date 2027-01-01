import pytest
from src.indicators.canonical_batch12 import stoch_rsi, tsi, rmi, rvi, ultimate_oscillator


def test_stoch_rsi_uptrend():
    # داده صاف → RSI=100 → stoch_rsi همه NaN (mn==mx)
    # داده oscillating → RSI نوسانی → stoch_rsi مقدار دارد
    import numpy as np
    c = [100 + 5 * np.sin(i / 3) + i * 0.1 for i in range(80)]
    r = stoch_rsi(c, 14, 14, 3, 3)
    assert r["current_k"] is not None, "RSI oscillating باید stoch_rsi بدهد"
    assert r["current_d"] is not None


def test_tsi_uptrend():
    c = list(range(100, 200))
    r = tsi(c, 25, 13, 13)
    assert r["current"] is not None


def test_rmi_uptrend():
    c = list(range(100, 180))
    r = rmi(c, 14, 4)
    assert r["current"] is not None


def test_rvi_uptrend():
    n = 60
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    r = rvi(h, l, c, 10)
    assert r["current"] is not None


def test_ultimate_uptrend():
    n = 60
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    r = ultimate_oscillator(h, l, c, 7, 14, 28)
    assert r["current"] is not None
