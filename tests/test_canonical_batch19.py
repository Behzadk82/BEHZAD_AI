import pytest
from src.indicators.canonical_batch19 import (
    pivot_points_classic, fibonacci_pivots, camarilla_pivots, woodie_pivots,
    demark_pivots, fibonacci_retracement, fibonacci_extension, fibonacci_time_zones,
    fibonacci_arcs, fibonacci_fans, gann_fan, gann_angles, donchian_sr,
    auto_support_resistance, dynamic_support_resistance, floor_trader_pivots,
    cpr, supply_demand_zones, previous_hl, weekly_monthly_pivots,
)


def _ohlc(n=30):
    return ([100 + i for i in range(n)], [99 + i for i in range(n)], [99.5 + i for i in range(n)])


def test_all_pivots_exist():
    h, l, c = _ohlc()
    assert pivot_points_classic(h, l, c)["pivot"] is not None
    assert fibonacci_pivots(h, l, c)["pivot"] is not None
    assert camarilla_pivots(h, l, c)["r1"] is not None
    assert woodie_pivots(h, l, c)["pivot"] is not None
    assert demark_pivots(h, l, c)["pivot"] is not None


def test_fibonacci():
    h, l, c = _ohlc()
    assert fibonacci_retracement(h, l)["50%"] is not None
    assert fibonacci_extension(h, l)["161.8%"] is not None
    assert fibonacci_time_zones(h, l)["current"] is not None


def test_gann():
    h, l, c = _ohlc()
    assert "angles" in gann_angles(h, l)
    assert "note" in gann_fan(h, l)


def test_support_resistance():
    h, l, c = _ohlc()
    assert donchian_sr(h, l)["support"] is not None
    assert auto_support_resistance(h, l)["resistance"] is not None
    assert dynamic_support_resistance(c)["center"] is not None


def test_floor_cpr():
    h, l, c = _ohlc()
    assert floor_trader_pivots(h, l, c)["pivot"] is not None
    assert cpr(h, l, c)["pivot"] is not None


def test_zones_prev():
    h, l, c = _ohlc()
    assert supply_demand_zones(h, l)["supply_zone"] is not None
    assert previous_hl(h, l)["prev_high"] is not None
    assert weekly_monthly_pivots(h, l, c)["pivot"] is not None
