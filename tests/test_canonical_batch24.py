import pytest
from src.indicators.canonical_batch24 import *
def test_all():
    a = [100, 110, 105, 120, 115] * 10
    d = [50, 60, 55, 70, 65] * 10
    uv = [1000] * 50
    dv = [500] * 50
    assert advance_decline_line(a, d)["current"] is not None
    assert advance_decline_ratio(100, 50)["value"] == 2.0
    assert advance_decline_volume_line(uv, dv)["current"] is not None
    assert mcclellan_oscillator(a, d)["current"] is not None
    assert mcclellan_summation_index(a, d)["current"] is not None
    assert arms_index_trin(100, 50, 1000, 500)["trin"] == 1.0
    assert new_highs_lows(10, 5)["ratio"] == 2.0
    assert high_low_index(10, 5)["value"] == pytest.approx(33.33, abs=0.1)
    assert bullish_percent_index(30, 100)["value"] == 30.0
    assert zweig_breadth_thrust(a, d)["current"] is not None
    assert market_momentum(a, d)["current"] is not None
    assert market_participation_ratio(30, 100)["value"] == 0.3
    assert up_down_volume(1000, 500)["ratio"] == 2.0
    assert pos_neg_symbols_ratio(50, 100)["value"] == 0.5
    assert above_ma20_pct(70, 100)["value"] == 70.0
    assert above_ma50_pct(60, 100)["value"] == 60.0
    assert above_ma200_pct(50, 100)["value"] == 50.0
    assert pos_rel_strength_pct(40, 100)["value"] == 40.0
    assert trade_value_concentration(100, 500)["value"] == 0.2
    assert industry_participation_pct(0.05, 0.02)["value"] == 2.5
