"""Tests for canonical 280 batch 7."""
import numpy as np
import pytest
from src.indicators.canonical_batch7 import ichimoku, trix, dema, tema, vwma


def test_ichimoku_basic():
    n = 100
    h = [100 + i * 0.5 for i in range(n)]
    l = [99 + i * 0.5 for i in range(n)]
    r = ichimoku(h, l, 9, 26, 52, 26)
    assert r["current_tenkan"] is not None
    assert r["current_kijun"] is not None


def test_trix_uptrend():
    c = list(range(100, 250))  # 150 bars
    r = trix(c, 15, 9)
    assert r["current"] is not None


def test_dema_uptrend():
    c = list(range(100, 160))
    r = dema(c, 20)
    assert r["current"] is not None
    assert r["current"] > 130


def test_tema_uptrend():
    c = list(range(100, 200))  # 100 bars
    r = tema(c, 20)
    assert r["current"] is not None


def test_vwma_basic():
    c = [100 + i for i in range(30)]
    v = [1000 for _ in range(30)]
    r = vwma(c, v, 10)
    assert r["current"] is not None
    # VWMA with equal volume = SMA
    expected_sma = sum(c[-10:]) / 10
    assert abs(r["current"] - expected_sma) < 1e-9
