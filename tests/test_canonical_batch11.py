import pytest
from src.indicators.canonical_batch11 import (
    lr_slope, lr_indicator, trend_intensity_index, chande_trend_meter,
    stc, kst, elder_ray,
)


def test_lr_slope_positive():
    c = [100 + 2 * i for i in range(30)]
    r = lr_slope(c, 14)
    assert r["current"] is not None
    assert abs(r["current"] - 2.0) < 0.01


def test_lr_indicator():
    c = [100 + 2 * i for i in range(30)]
    r = lr_indicator(c, 14)
    assert r["current"] is not None


def test_tii_uptrend():
    c = list(range(100, 140))
    r = trend_intensity_index(c, 14)
    assert r["current"] == 100.0


def test_chande_ctm():
    c = list(range(100, 140))
    r = chande_trend_meter(c, 14)
    assert r["current"] == 100.0  # all up


def test_stc_uptrend():
    c = list(range(100, 200))
    r = stc(c, 23, 50, 10)
    assert r["current"] is not None


def test_kst_uptrend():
    c = list(range(100, 250))  # 150 bars
    r = kst(c)
    assert r["current"] is not None


def test_elder_ray():
    h = [105 + i for i in range(30)]
    l = [99 + i for i in range(30)]
    c = [102 + i for i in range(30)]
    r = elder_ray(h, l, c, 13)
    assert r["current_bull"] is not None
    assert r["current_bear"] is not None
