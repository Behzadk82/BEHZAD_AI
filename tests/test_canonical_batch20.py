import pytest
from src.indicators.canonical_batch20 import (
    smart_money_flow, mfi_132, cmf_133, ad_line_134, obv_divergence,
    volume_delta, cvd, buying_pressure, selling_pressure, buy_sell_ratio,
    net_money_flow, money_flow_oscillator, volume_imbalance, price_volume_trend,
    weis_wave_volume, effort_vs_result, relative_volume_strength, volume_climax,
    up_down_volume_ratio, large_trade_volume_ratio,
)


def _ohlcv(n=50):
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    v = [1000 + (i % 5) * 100 for i in range(n)]
    return h, l, c, v


def test_smf():
    h, l, c, v = _ohlcv()
    assert smart_money_flow(h, l, c, v, 20)["current"] is not None

def test_mfi_132():
    h, l, c, v = _ohlcv()
    assert mfi_132(h, l, c, v, 14)["current"] is not None

def test_cmf_133():
    h, l, c, v = _ohlcv()
    assert cmf_133(h, l, c, v, 20)["current"] is not None

def test_ad_134():
    h, l, c, v = _ohlcv()
    assert ad_line_134(h, l, c, v)["current"] is not None

def test_obv_div():
    c = list(range(100, 150))
    v = [1000] * 50
    assert obv_divergence(c, v, 5)["current"] is not None

def test_vol_delta():
    h, l, c, v = _ohlcv()
    assert volume_delta(h, l, c, v)["current"] is not None

def test_cvd():
    h, l, c, v = _ohlcv()
    assert cvd(h, l, c, v)["current"] is not None

def test_bp():
    h, l, c, v = _ohlcv()
    assert buying_pressure(h, l, c, v)["current"] is not None

def test_sp():
    h, l, c, v = _ohlcv()
    assert selling_pressure(h, l, c, v)["current"] is not None

def test_bs_ratio():
    h, l, c, v = _ohlcv()
    assert buy_sell_ratio(h, l, c, v)["current"] is not None

def test_nmf():
    h, l, c, v = _ohlcv()
    assert net_money_flow(h, l, c, v, 20)["current"] is not None

def test_mfo():
    h, l, c, v = _ohlcv(60)
    assert money_flow_oscillator(h, l, c, v, 5, 20)["current"] is not None

def test_vol_imb():
    h, l, c, v = _ohlcv()
    assert volume_imbalance(h, l, c, v, 20)["current"] is not None

def test_pvt():
    c = list(range(100, 140))
    v = [1000] * 40
    assert price_volume_trend(c, v)["current"] is not None

def test_weis():
    c = list(range(100, 150))
    v = [1000] * 50
    assert weis_wave_volume(c, v)["current"] is not None

def test_effort():
    h, l, c, v = _ohlcv(60)
    assert effort_vs_result(h, l, c, v, 14)["current"] is not None

def test_rvs():
    c = list(range(100, 150))
    v = [1000] * 50
    assert relative_volume_strength(c, v, 20)["current"] is not None

def test_climax():
    v = [1000] * 25 + [5000]
    assert volume_climax(v, 20, 2.0)["current"] == 1.0

def test_ud_ratio():
    c = [100, 101, 100, 101, 100, 101] * 10
    v = [1000] * 60
    assert up_down_volume_ratio(c, v)["current"] is not None

def test_large_trade():
    v = [1000] * 25 + [5000, 1000, 1000, 1000, 1000]
    assert large_trade_volume_ratio(v, 2.0, 20)["current"] is not None
