"""Stage 06 macro gaps: derived spreads, intermarket association and the catalog.

Six public macro functions were never referenced by any test:
`list_indicators`, `rate_differential`, `inflation_adjusted_return`,
`series_change`, `intermarket_correlations` and `macro_intermarket_snapshot`.
The tests pin the derived arithmetic, the explicit no-causality stance and the
fail-closed behaviour on non-finite or mismatched input.
"""

from __future__ import annotations

import math

import pytest

from src.macro.catalog import MACRO_INDICATOR_CATALOG, get_indicator_definition, list_indicators
from src.macro.engine import (
    MacroInputError,
    correlation,
    inflation_adjusted_return,
    intermarket_correlations,
    macro_intermarket_snapshot,
    rate_differential,
    series_change,
)


def test_list_indicators_returns_every_catalog_entry_sorted():
    items = list_indicators()

    assert len(items) == len(MACRO_INDICATOR_CATALOG)
    codes = [item["indicator_code"] for item in items]
    assert codes == sorted(codes)
    assert all(set(item) >= {"indicator_code", "name", "category", "unit", "frequencies"} for item in items)


def test_list_indicators_filters_by_category():
    inflation = list_indicators("inflation")

    assert inflation
    assert all(item["category"] == "inflation" for item in inflation)
    assert {item["indicator_code"] for item in inflation} >= {"CPI_INDEX", "CPI_INFLATION_YOY"}


def test_list_indicators_returns_empty_for_unknown_category():
    assert list_indicators("no_such_category") == []


def test_catalog_has_no_observed_values():
    # the catalog declares contracts, never observations
    for code in MACRO_INDICATOR_CATALOG:
        definition = get_indicator_definition(code)
        assert "value" not in definition
        assert "observed_value" not in definition


def test_rate_differential_subtracts_rates():
    assert rate_differential(0.23, 0.05) == pytest.approx(0.18)
    assert rate_differential(5, 7) == pytest.approx(-2)


def test_rate_differential_rejects_non_finite_input():
    with pytest.raises(MacroInputError):
        rate_differential(float("nan"), 0.1)
    with pytest.raises(MacroInputError):
        rate_differential(0.1, float("inf"))


def test_inflation_adjusted_return_uses_fisher_relation():
    result = inflation_adjusted_return(0.20, 0.10)

    assert result == pytest.approx((1.20 / 1.10) - 1)
    assert math.isfinite(result)


def test_inflation_adjusted_return_rejects_impossible_rates():
    with pytest.raises(MacroInputError):
        inflation_adjusted_return(-1.0, 0.1)
    with pytest.raises(MacroInputError):
        inflation_adjusted_return(0.1, -1.0)
    with pytest.raises(MacroInputError):
        inflation_adjusted_return(float("inf"), 0.1)


def test_series_change_reports_absolute_and_percentage_change():
    result = series_change([100, 110, 125])

    assert result["absolute_change"] == pytest.approx(25)
    assert result["percentage_change"] == pytest.approx(0.25)
    assert result["observations"] == 3


def test_series_change_uses_first_and_last_observation_only():
    flat_then_rise = series_change([100, 50, 120])
    rise_then_flat = series_change([100, 150, 120])

    assert flat_then_rise["absolute_change"] == pytest.approx(20)
    assert rise_then_flat["absolute_change"] == pytest.approx(20)
    assert flat_then_rise["percentage_change"] == rise_then_flat["percentage_change"]


def test_series_change_rejects_zero_base_and_bad_input():
    with pytest.raises(MacroInputError):
        series_change([0, 10])
    with pytest.raises(MacroInputError):
        series_change([])
    with pytest.raises(MacroInputError):
        series_change([1, float("nan")])


def test_intermarket_correlations_builds_a_symmetric_matrix():
    up = [1.0, 2.0, 3.0, 4.0]
    down = [4.0, 3.0, 2.0, 1.0]

    result = intermarket_correlations({"A": up, "B": down})

    assert result["observations"] == 4
    assert result["method"] == "pearson_correlation"
    assert result["causality_claimed"] is False
    assert result["correlation_matrix"]["A"]["A"] == pytest.approx(1.0)
    assert result["correlation_matrix"]["A"]["B"] == pytest.approx(-1.0)
    assert result["correlation_matrix"]["A"]["B"] == pytest.approx(
        result["correlation_matrix"]["B"]["A"]
    )
    assert result["benchmark_correlations"] == {}


def test_intermarket_correlations_adds_benchmark_values():
    series = {"A": [1.0, 2.0, 3.0], "B": [2.0, 4.0, 6.0], "C": [3.0, 2.0, 1.0]}

    result = intermarket_correlations(series, benchmark_key="B")

    assert result["benchmark_correlations"]["B"] == pytest.approx(1.0)
    assert result["benchmark_correlations"]["A"] == pytest.approx(1.0)


def test_intermarket_correlations_rejects_bad_input():
    with pytest.raises(MacroInputError):
        intermarket_correlations({"A": [1.0, 2.0]})
    with pytest.raises(MacroInputError):
        intermarket_correlations("not-a-dict")
    with pytest.raises(MacroInputError):
        intermarket_correlations({"A": [1.0, 2.0], "B": [1.0, 2.0, 3.0]})
    with pytest.raises(MacroInputError):
        intermarket_correlations({"A": [1.0, 2.0], "B": [2.0, 3.0]}, benchmark_key="missing")


def test_intermarket_correlation_matches_standalone_correlation():
    left = [1.0, 2.0, 4.0, 8.0]
    right = [2.0, 3.0, 5.0, 9.0]

    result = intermarket_correlations({"L": left, "R": right})

    assert result["correlation_matrix"]["L"]["R"] == pytest.approx(correlation(left, right))


def test_macro_intermarket_snapshot_reports_complete_and_partial_states():
    complete = macro_intermarket_snapshot({"CPI_INFLATION_YOY": 40.0, "POLICY_RATE": 23.0})

    assert complete["stage"] == "06"
    assert complete["status"] == "complete"
    assert complete["missing_indicators"] == []
    assert complete["investment_signal"] is False
    assert complete["indicators"] == {"CPI_INFLATION_YOY": 40.0, "POLICY_RATE": 23.0}
    assert complete["intermarket"] is None

    partial = macro_intermarket_snapshot({"CPI_INFLATION_YOY": None, "POLICY_RATE": 23.0})

    assert partial["status"] == "partial"
    assert partial["missing_indicators"] == ["CPI_INFLATION_YOY"]
    assert partial["indicators"] == {"POLICY_RATE": 23.0}


def test_macro_intermarket_snapshot_includes_supplied_correlations():
    snapshot = macro_intermarket_snapshot(
        {"POLICY_RATE": 23.0},
        series={"A": [1.0, 2.0, 3.0], "B": [3.0, 2.0, 1.0]},
    )

    assert snapshot["intermarket"]["observations"] == 3
    assert snapshot["intermarket"]["causality_claimed"] is False


def test_macro_intermarket_snapshot_rejects_bad_input():
    with pytest.raises(MacroInputError):
        macro_intermarket_snapshot("not-a-dict")
    with pytest.raises(MacroInputError):
        macro_intermarket_snapshot({"POLICY_RATE": "abc"})
    with pytest.raises(MacroInputError):
        macro_intermarket_snapshot({"POLICY_RATE": float("inf")})
