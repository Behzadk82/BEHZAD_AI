"""Tests for canonical 280 batch 1."""
import numpy as np
import pytest
from src.indicators.canonical_batch1 import (
    aroon, aroon_oscillator, vortex, dpo, price_channel,
)


def test_aroon_rising_series():
    high = [10, 11, 12, 13, 14, 15, 16]
    low = [9, 10, 11, 12, 13, 14, 15]
    r = aroon(high, low, period=5)
    assert r["aroon_up"][-1] == 100.0
    assert r["aroon_down"][-1] == 20.0


def test_aroon_falling_series():
    high = [16, 15, 14, 13, 12, 11, 10]
    low = [15, 14, 13, 12, 11, 10, 9]
    r = aroon(high, low, period=5)
    assert r["aroon_up"][-1] == 20.0
    assert r["aroon_down"][-1] == 100.0


def test_aroon_oscillator_positive():
    high = [10, 11, 12, 13, 14, 15, 16]
    low = [9, 10, 11, 12, 13, 14, 15]
    r = aroon_oscillator(high, low, period=5)
    assert r["aroon_oscillator"][-1] == 80.0


def test_dpo_constant_series():
    c = [100.0] * 40
    r = dpo(c, period=20)
    valid = r["dpo"][~np.isnan(r["dpo"])]
    assert len(valid) > 0
    assert np.allclose(valid, 0.0)


def test_price_channel_simple():
    high = [10, 12, 15, 13, 11, 14, 16, 12]
    low = [8, 9, 11, 10, 8, 11, 13, 9]
    r = price_channel(high, low, period=3)
    assert r["upper"][2] == 15.0
    assert r["lower"][2] == 8.0
    assert r["upper"][6] == 16.0
    assert r["lower"][6] == 8.0


def test_vortex_uptrend():
    high = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]
    low = [9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19]
    close = [9.5, 10.5, 11.5, 12.5, 13.5, 14.5, 15.5, 16.5, 17.5, 18.5, 19.5]
    r = vortex(high, low, close, period=5)
    vp = r["vi_plus"][~np.isnan(r["vi_plus"])]
    vm = r["vi_minus"][~np.isnan(r["vi_minus"])]
    assert len(vp) > 0
    assert vp[-1] > vm[-1]
