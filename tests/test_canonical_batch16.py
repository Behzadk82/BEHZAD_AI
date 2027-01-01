import pytest
from src.indicators.canonical_batch16 import kdj, dmi_oscillator


def test_kdj_uptrend():
    n = 60
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    r = kdj(h, l, c, 9, 3, 3)
    assert r["current_k"] is not None
    assert r["current_d"] is not None
    assert r["current_j"] is not None


def test_dmi_oscillator_uptrend():
    n = 100
    h = [100 + i * 2 for i in range(n)]
    l = [99 + i * 2 for i in range(n)]
    c = [99.5 + i * 2 for i in range(n)]
    r = dmi_oscillator(h, l, c, 14)
    assert r["current"] is not None
