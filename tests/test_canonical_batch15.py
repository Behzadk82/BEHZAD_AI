import pytest
from src.indicators.canonical_batch15 import (
    bop, elder_force_index, bull_bear_power, psychological_line, smi
)


def test_bop():
    n = 30
    o = [100 + i * 0.5 for i in range(n)]
    h = [101 + i * 0.5 for i in range(n)]
    l = [99 + i * 0.5 for i in range(n)]
    c = [100.5 + i * 0.5 for i in range(n)]
    r = bop(o, h, l, c, 14)
    assert r["current"] is not None


def test_elder_force():
    c = list(range(100, 150))
    v = [1000 for _ in range(50)]
    r = elder_force_index(c, v, 13)
    assert r["current"] is not None


def test_bull_bear():
    n = 30
    h = [101 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [100 + i for i in range(n)]
    r = bull_bear_power(h, l, c, 13)
    assert r["current_bull"] is not None


def test_psy_uptrend():
    c = list(range(100, 130))
    r = psychological_line(c, 12)
    assert r["current"] == 100.0


def test_smi_uptrend():
    n = 60
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    r = smi(h, l, c, 14, 3, 3)
    assert r["current"] is not None
