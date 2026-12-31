"""Tests for canonical 280 batch 4."""
import numpy as np
import pytest
from src.indicators.canonical_batch4 import obv, vwap, mfi, accumulation_distribution, cmf


def test_obv_uptrend_positive():
    c = [100, 101, 102, 103, 104, 105]
    v = [1000, 1500, 1200, 1800, 900, 1600]
    r = obv(c, v)
    # همه افزایشی → OBV افزایشی
    assert r["current"] == sum(v[1:])


def test_vwap_basic():
    h = [105, 106, 107, 108, 109, 110]
    l = [100, 101, 102, 103, 104, 105]
    c = [102, 103, 104, 105, 106, 107]
    v = [100, 100, 100, 100, 100, 100]
    r = vwap(h, l, c, v)
    # VWAP باید بین min و max باشد
    assert r["current"] is not None
    assert 100 < r["current"] < 110


def test_mfi_uptrend():
    h = [100 + i * 1.2 for i in range(30)]
    l = [99 + i * 1.2 for i in range(30)]
    c = [99.5 + i * 1.2 for i in range(30)]
    v = [1000 + i * 10 for i in range(30)]
    r = mfi(h, l, c, v, 14)
    assert r["current"] is not None
    assert r["current"] > 50


def test_ad_line_uptrend():
    h = [100 + i for i in range(20)]
    l = [99 + i for i in range(20)]
    c = [99.8 + i for i in range(20)]
    v = [1000 for _ in range(20)]
    r = accumulation_distribution(h, l, c, v)
    # قیمت نزدیک سقف → MFM مثبت → AD افزایشی
    assert r["current"] > 0


def test_cmf_basic():
    h = [100 + i * 0.5 for i in range(30)]
    l = [99 + i * 0.5 for i in range(30)]
    c = [99.8 + i * 0.5 for i in range(30)]
    v = [1000 for _ in range(30)]
    r = cmf(h, l, c, v, 20)
    assert r["current"] is not None
    assert -1 <= r["current"] <= 1
