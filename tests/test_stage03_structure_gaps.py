"""Stage 03 structure-analysis gaps and safety contract.

Three public engine functions were never referenced by any test
(`swing_points`, `break_of_structure`, `phase_034_supply_demand_zones`), and
the module documents itself as "descriptive analytics only; never emits
buy/sell signals". Both gaps are closed here.

The break-of-structure test also pins a look-ahead fix: a swing level may only
be compared against a close once `right` later candles have confirmed it.
"""

from __future__ import annotations

import math

import pytest

from src.technical_analysis import engine
from src.technical_analysis.engine import (
    TechnicalAnalysisInputError,
    break_of_structure,
    phase_034_supply_demand_zones,
    swing_points,
    analyze_price_action,
)

HIGH = [10, 11, 12, 13, 14, 20, 14, 13, 12, 11, 10]
LOW = [5, 4, 3, 2, 1, -5, 1, 2, 3, 4, 5]


def _ohlcv(length=120):
    close = [100.0 + i * 0.4 + (i % 5) * 0.6 for i in range(length)]
    open_ = [close[0]] + close[:-1]
    high = [max(o, c) + 1.0 for o, c in zip(open_, close)]
    low = [min(o, c) - 1.0 for o, c in zip(open_, close)]
    volume = [1000.0 + i * 10.0 for i in range(length)]
    return open_, high, low, close, volume


def test_swing_points_detects_confirmed_pivots():
    result = swing_points(HIGH, LOW, left=2, right=2)

    assert result["swing_highs"] == [{"index": 5, "price": 20.0}]
    assert result["swing_lows"] == [{"index": 5, "price": -5.0}]


def test_swing_points_requires_confirmation_candles():
    # Only five candles follow index 5, so right=6 can never be satisfied and
    # no pivot may be reported.
    result = swing_points(HIGH, LOW, left=2, right=6)

    assert result["swing_highs"] == []
    assert result["swing_lows"] == []


def test_swing_points_rejects_bad_input():
    with pytest.raises(TechnicalAnalysisInputError):
        swing_points(HIGH, LOW[:-1])
    with pytest.raises(TechnicalAnalysisInputError):
        swing_points([], [])
    with pytest.raises(TechnicalAnalysisInputError):
        swing_points(["a"] * 5, LOW)
    with pytest.raises(TechnicalAnalysisInputError):
        swing_points([1.0, float("inf"), 2.0, 3.0, 4.0], [1.0, 2.0, 3.0, 4.0, 5.0])
    with pytest.raises(TechnicalAnalysisInputError):
        swing_points(HIGH, LOW, left=0)
    with pytest.raises(TechnicalAnalysisInputError):
        swing_points(HIGH, LOW, right=-1)


def test_break_of_structure_does_not_use_unconfirmed_swing_levels():
    # The swing high at index 5 is only confirmed at index 7 (right=2).
    # The close first exceeds 20 at index 6, which must not be reported.
    close = [15, 16, 17, 18, 19, 21, 25, 26, 27, 28, 29]

    events = break_of_structure(close, HIGH, LOW, left=2, right=2)

    assert events, "expected an upward level break after confirmation"
    assert events[0]["event"] == "upward_level_break"
    assert events[0]["reference"] == 20.0
    assert events[0]["index"] >= 5 + 2
    assert all(event["index"] >= 7 for event in events)


def test_break_of_structure_reports_downward_break_after_confirmation():
    close = [15, 14, 13, 12, 11, 0, -10, -11, -12, -13, -14]

    events = break_of_structure(close, HIGH, LOW, left=2, right=2)

    downward = [event for event in events if event["event"] == "downward_level_break"]
    assert downward, "expected a downward level break"
    assert downward[0]["reference"] == -5.0
    assert downward[0]["index"] >= 7


def test_break_of_structure_returns_no_events_without_break():
    close = [10, 10.5, 11, 11.5, 12, 12.5, 13, 13.5, 14, 14.5, 15]

    assert break_of_structure(close, HIGH, LOW) == []


def test_break_of_structure_rejects_bad_close():
    with pytest.raises(TechnicalAnalysisInputError):
        break_of_structure([], HIGH, LOW)
    with pytest.raises(TechnicalAnalysisInputError):
        break_of_structure(["x"] * 11, HIGH, LOW)


def test_supply_demand_zones_are_descriptive_only():
    close = [15, 16, 17, 18, 19, 21, 25, 26, 27, 28, 29]

    result = phase_034_supply_demand_zones(HIGH, LOW, close)

    assert result["trading_signal"] is False
    assert result["status"] == "calculated"
    assert result["zones"], "expected at least one zone"
    for zone in result["zones"]:
        assert zone["type"] in {"supply", "demand"}
        assert zone["lower"] <= zone["upper"]
        assert zone["status"] in {"revisited", "unrevisited"}
        assert zone["method"]


def test_supply_demand_zones_report_insufficient_swings():
    result = phase_034_supply_demand_zones([1, 2, 3, 4], [1, 2, 3, 4], [1, 2, 3, 4])

    assert result["status"] == "insufficient_swings"
    assert result["zones"] == []
    assert result["trading_signal"] is False


def test_supply_demand_zones_reject_mismatched_lengths():
    with pytest.raises(TechnicalAnalysisInputError):
        phase_034_supply_demand_zones(HIGH, LOW, [1.0, 2.0])


def _walk(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key, item
            yield from _walk(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _walk(item)


def test_price_action_analysis_never_emits_a_trading_signal():
    open_, high, low, close, volume = _ohlcv()

    result = analyze_price_action(open_, high, low, close, volume)

    signal_flags = [item for key, item in _walk(result) if key == "trading_signal"]
    assert signal_flags, "analysis output should state its trading-signal stance"
    assert all(flag is False for flag in signal_flags)


def test_price_action_analysis_output_contains_no_non_finite_numbers():
    open_, high, low, close, volume = _ohlcv()

    result = analyze_price_action(open_, high, low, close, volume)

    for _key, item in _walk(result):
        if isinstance(item, float):
            assert math.isfinite(item), f"non-finite value in analysis output: {item}"


def test_engine_declares_a_single_input_error_type():
    assert issubclass(engine.TechnicalAnalysisInputError, ValueError)
