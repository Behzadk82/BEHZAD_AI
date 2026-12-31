"""Tests for canonical 280 batch 8."""
import numpy as np
import pytest
from src.indicators.canonical_batch8 import linear_regression, beta, z_score, skewness, kurtosis


def test_lr_uptrend_slope_positive():
    c = [100 + 2 * i for i in range(30)]
    r = linear_regression(c, 20)
    assert r["current_slope"] is not None
    assert abs(r["current_slope"] - 2.0) < 0.01


def test_beta_self():
    # beta(x, x) = 1
    x = [0.01, -0.02, 0.03, 0.00, 0.01, 0.02, -0.01, 0.02, 0.01, -0.01] * 3
    r = beta(x, x, 20)
    assert r["current"] is not None
    assert abs(r["current"] - 1.0) < 0.01


def test_z_score_std_zero():
    c = [100.0] * 30
    r = z_score(c, 20)
    assert r["current"] is None  # sigma = 0 → NaN


def test_z_score_rising():
    c = list(range(100, 130))
    r = z_score(c, 20)
    assert r["current"] is not None
    # مقدار x از میانگین بالاتر → Z مثبت
    assert r["current"] > 0


def test_skewness_symmetric():
    c = [100, 101, 102, 101, 100] * 6
    r = skewness(c, 20)
    assert r["current"] is not None
    # symmetric → skew ≈ 0
    assert abs(r["current"]) < 0.5


def test_kurtosis_returns_value():
    c = list(range(100, 130))
    r = kurtosis(c, 20)
    assert r["current"] is not None
