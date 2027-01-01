import pytest
from src.indicators.canonical_batch14 import (
    connors_rsi, cmo, qstick, relative_momentum, price_oscillator
)


def test_connors_rsi():
    c = list(range(100, 250))  # 150 bars
    r = connors_rsi(c, 3, 2, 100)
    assert r["current"] is not None


def test_cmo_uptrend():
    c = list(range(100, 160))
    r = cmo(c, 14)
    assert r["current"] is not None
    assert r["current"] > 50


def test_qstick():
    o = list(range(99, 159))
    c = list(range(100, 160))
    r = qstick(o, c, 10)
    assert r["current"] == 1.0


def test_rel_momentum():
    c = [100 * (1.05 ** i) for i in range(30)]
    r = relative_momentum(c, 12)
    assert r["current"] is not None


def test_price_oscillator():
    c = list(range(100, 180))
    r = price_oscillator(c, 12, 26)
    assert r["current"] is not None
