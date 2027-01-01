import pytest
from src.indicators.canonical_batch18 import (
    normalized_atr, keltner_channels, donchian_channels, standard_deviation,
    historical_volatility, chaikin_volatility, ulcer_index, mass_index,
    volatility_ratio, average_range, true_range, ma_envelopes,
    projection_bands, fractal_chaos_bands, squeeze_momentum, relative_volatility_index,
)


def _ohlc(n=60):
    h = [100 + i + 2 for i in range(n)]
    l = [100 + i - 2 for i in range(n)]
    c = [100 + i for i in range(n)]
    return h, l, c


def test_natr_95():
    h, l, c = _ohlc()
    assert normalized_atr(h, l, c, 14)["current"] is not None


def test_keltner_96():
    h, l, c = _ohlc()
    r = keltner_channels(h, l, c)
    assert r["current_middle"] is not None


def test_donchian_97():
    h, l, c = _ohlc()
    r = donchian_channels(h, l, 20)
    assert r["current_upper"] is not None


def test_stddev_98():
    c = [100 + i for i in range(30)]
    assert standard_deviation(c, 20)["current"] is not None


def test_hv_99():
    c = [100 * (1.01 ** i) for i in range(30)]
    assert historical_volatility(c, 20)["current"] is not None


def test_chaikin_vol_100():
    h, l, c = _ohlc()
    assert chaikin_volatility(h, l)["current"] is not None


def test_ulcer_101():
    c = [100 + i for i in range(20)]
    assert ulcer_index(c, 14)["current"] is not None


def test_mass_index_102():
    h, l, c = _ohlc(60)
    assert mass_index(h, l)["current"] is not None


def test_vol_ratio_103():
    h, l, c = _ohlc(30)
    assert volatility_ratio(h, l, c)["current"] is not None


def test_avg_range_104():
    h, l, c = _ohlc()
    assert average_range(h, l)["current"] is not None


def test_tr_105():
    h, l, c = _ohlc()
    assert true_range(h, l, c)["current"] is not None


def test_envelopes_106():
    c = [100 + i for i in range(30)]
    r = ma_envelopes(c, 20)
    assert r["current_upper"] is not None


def test_projection_107():
    h, l, c = _ohlc()
    r = projection_bands(h, l, 14)
    assert r["current_upper"] is not None


def test_fcb_108():
    h, l, c = _ohlc()
    r = fractal_chaos_bands(h, l, 10)
    assert r["current_upper"] is not None


def test_squeeze_109():
    h, l, c = _ohlc()
    assert squeeze_momentum(h, l, c, 20)["current"] is not None


def test_rvi_vol_110():
    # داده صاف → up-only → std_up=std_down=0 → NaN
    # داده oscillating → up/down mixed → std>0 → RVI valid
    import numpy as np
    c = [100 + 5 * np.sin(i / 3) for i in range(60)]
    assert relative_volatility_index(c, 14)["current"] is not None
