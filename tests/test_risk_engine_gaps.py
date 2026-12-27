"""Stage 13 risk engine preparation: drawdown series and the aggregate risk report.

This file is preparation evidence for the reserved risk stage. It does not
activate the stage, add registry capabilities or claim acceptance. It covers the
two public entry points that had no test reference at all: `drawdown_series` and
`risk_report`.
"""

from __future__ import annotations

import math

import pytest

from src.risk.engine import (
    drawdown_series,
    historical_expected_shortfall,
    historical_var,
    maximum_drawdown,
    risk_report,
    volatility,
)

RETURNS = [0.01, -0.02, 0.015, -0.005, 0.02, -0.01]


def test_drawdown_series_tracks_the_running_peak():
    series = drawdown_series([100.0, 120.0, 90.0, 150.0])

    assert series == [
        pytest.approx(0.0),
        pytest.approx(0.0),
        pytest.approx(-0.25),
        pytest.approx(0.0),
    ]


def test_drawdown_series_reports_none_when_peak_is_not_positive():
    assert drawdown_series([0.0, 0.0]) == [None, None]


def test_drawdown_series_validates_input():
    with pytest.raises(ValueError, match="equity is required"):
        drawdown_series(None)
    with pytest.raises(ValueError, match="invalid equity"):
        drawdown_series([])
    with pytest.raises(ValueError, match="invalid equity"):
        drawdown_series([100.0, float("nan")])


def test_maximum_drawdown_matches_the_series_minimum():
    equity = [100.0, 120.0, 90.0, 150.0]

    assert maximum_drawdown(equity) == pytest.approx(abs(min(drawdown_series(equity))))
    assert maximum_drawdown([0.0]) is None


def test_risk_report_combines_volatility_var_and_expected_shortfall():
    report = risk_report(RETURNS, confidence=0.9, periods_per_year=252)
    period_vol, annual_vol = volatility(RETURNS, 252)

    assert report["observations"] == len(RETURNS)
    assert report["volatility_period"] == pytest.approx(period_vol)
    assert report["volatility_annualized"] == pytest.approx(annual_vol)
    assert report["historical_var"] == pytest.approx(historical_var(RETURNS, 0.9))
    assert report["historical_expected_shortfall"] == pytest.approx(
        historical_expected_shortfall(RETURNS, 0.9)
    )
    assert "maximum_drawdown" not in report


def test_risk_report_includes_drawdown_only_when_equity_is_supplied():
    equity = [100.0, 105.0, 95.0, 110.0]

    report = risk_report(RETURNS, equity=equity)

    assert report["maximum_drawdown"] == pytest.approx(maximum_drawdown(equity))
    assert report["maximum_drawdown"] >= 0


def test_risk_report_validates_inputs():
    with pytest.raises(ValueError, match="returns is required"):
        risk_report(None)
    with pytest.raises(ValueError, match="invalid returns"):
        risk_report([0.01])
    with pytest.raises(ValueError, match="confidence must be between 0 and 1"):
        risk_report(RETURNS, confidence=1.0)
    with pytest.raises(ValueError, match="periods_per_year must be positive"):
        risk_report(RETURNS, periods_per_year=0)
    with pytest.raises(ValueError, match="invalid equity"):
        risk_report(RETURNS, equity=[float("inf")])


def test_risk_report_values_are_finite_and_non_negative_where_required():
    report = risk_report(RETURNS, equity=[100.0, 90.0, 95.0])

    for key in ("volatility_period", "volatility_annualized", "historical_var",
                "historical_expected_shortfall", "maximum_drawdown"):
        assert math.isfinite(report[key])
        assert report[key] >= 0
