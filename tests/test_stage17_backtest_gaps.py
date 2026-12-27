"""Stage 17 backtesting gaps: return computation, sensitivity and perturbation
harnesses, point-in-time universe validation and the backtest repository.

Targets with no test reference: `calculate_returns`, `perturbation_scenarios`,
`validate_historical_universe`, `parameter_sensitivity`, `BacktestRepository`
including its paper-fill receipt, which previously sat outside the class body and
was therefore unreachable through the repository.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.backtest.engine import calculate_returns
from src.backtest.repository import BacktestRepository
from src.backtest.validation import (
    parameter_sensitivity,
    perturbation_scenarios,
    validate_historical_universe,
)
from src.core.database import Database

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def repository(tmp_path):
    database = Database(tmp_path / "backtest.sqlite3")
    database.initialize(ROOT / "database" / "schema")
    return BacktestRepository(database), database


def test_calculate_returns_uses_simple_period_returns():
    assert calculate_returns([100.0, 110.0, 99.0]) == [
        pytest.approx(0.1),
        pytest.approx(-0.1),
    ]


def test_calculate_returns_rejects_short_non_positive_and_non_finite_series():
    with pytest.raises(ValueError, match="At least two positive prices"):
        calculate_returns([100.0])
    with pytest.raises(ValueError, match="At least two positive prices"):
        calculate_returns([100.0, 0.0])
    with pytest.raises(ValueError, match="price must be finite"):
        calculate_returns([100.0, float("inf")])
    with pytest.raises(TypeError, match="price must be numeric"):
        calculate_returns([100.0, True])


def test_perturbation_scenarios_scale_costs_by_multipliers():
    calls = []

    def engine(prices, signals, fee_bps, slippage_bps):
        calls.append((fee_bps, slippage_bps))
        return {"cost": fee_bps + slippage_bps}

    scenarios = perturbation_scenarios([1.0, 2.0], [1.0, 0.0], engine, 10.0, 5.0)

    assert [row["fee_multiplier"] for row in scenarios] == [1, 1.5, 2]
    assert [row["slippage_multiplier"] for row in scenarios] == [1, 1.5, 2]
    assert calls == [(10.0, 5.0), (15.0, 7.5), (20.0, 10.0)]
    assert scenarios[1]["result"] == {"cost": 22.5}


def test_validate_historical_universe_requires_point_in_time_provenance():
    snapshot = [
        {"instrument_id": "A", "valid_from": "2026-01-01", "source_id": "s1"},
        {"instrument_id": "A", "valid_from": "2026-06-01", "source_id": "s2"},
        {"instrument_id": "B", "valid_from": "2026-01-01", "source_id": "s1"},
    ]

    result = validate_historical_universe(snapshot)

    assert result == {"valid": True, "instrument_count": 2, "source_count": 2}
    with pytest.raises(ValueError, match="historical universe snapshot required"):
        validate_historical_universe([])
    with pytest.raises(ValueError, match="each universe row needs"):
        validate_historical_universe([{"instrument_id": "A", "valid_from": "2026-01-01"}])


def test_parameter_sensitivity_evaluates_each_parameter_set():
    result = parameter_sensitivity(
        [{"window": 5}, {"window": 10}], lambda params: {"score": params["window"] / 10}
    )

    assert [row["parameters"] for row in result] == [{"window": 5}, {"window": 10}]
    assert [row["metrics"]["score"] for row in result] == [pytest.approx(0.5), pytest.approx(1.0)]
    with pytest.raises(ValueError, match="parameter_sets required"):
        parameter_sensitivity([], lambda params: {})
    with pytest.raises(TypeError, match="each parameter set must be a dict"):
        parameter_sensitivity([("window", 5)], lambda params: {})


def test_repository_saves_backtest_run_with_serialized_metrics(repository):
    repo, database = repository

    repo.save_run(
        "STRAT-1", "src-1", "2026-01-01", "2026-06-30", "DAILY", "adjusted",
        10.0, 5.0, {"sharpe": 1.2}, {"valid": True},
    )

    rows = database.execute_readonly("SELECT * FROM backtest_runs")
    assert len(rows) == 1
    row = rows[0]
    assert row["strategy_id"] == "STRAT-1"
    assert row["data_source_id"] == "src-1"
    assert row["adjustment_policy"] == "adjusted"
    assert row["fee_bps"] == pytest.approx(10.0)
    assert row["metrics_json"] == '{"sharpe": 1.2}'
    assert row["validation_json"] == '{"valid": true}'
    assert row["created_at"]


def test_repository_rejects_incomplete_or_inverted_ranges(repository):
    repo, database = repository

    with pytest.raises(ValueError, match="adjustment policy required"):
        repo.save_run("STRAT-1", "src-1", "2026-01-01", "2026-06-30", "DAILY", "", 0, 0, {}, {})
    with pytest.raises(ValueError, match="invalid data range"):
        repo.save_run(
            "STRAT-1", "src-1", "2026-06-30", "2026-01-01", "DAILY", "adjusted", 0, 0, {}, {}
        )
    assert database.execute_readonly("SELECT * FROM backtest_runs") == []


def test_repository_records_paper_fill_as_a_reachable_method(repository):
    repo, database = repository

    receipt = repo.record_fill(
        "INST-1", "BUY", 10, 100.5, 0.5, "src-1", "2026-12-01T10:00:00+00:00", "STRAT-1"
    )

    assert receipt == {"recorded": True, "paper_only": True}
    rows = database.execute_readonly("SELECT * FROM paper_trading_fills")
    assert len(rows) == 1
    assert rows[0]["side"] == "BUY"
    assert rows[0]["quantity"] == pytest.approx(10.0)
    assert rows[0]["price"] == pytest.approx(100.5)
    assert rows[0]["fee"] == pytest.approx(0.5)
    assert rows[0]["strategy_id"] == "STRAT-1"


def test_repository_rejects_invalid_paper_fills(repository):
    repo, database = repository

    for kwargs in (
        {"side": "HOLD"},
        {"quantity": 0},
        {"price": -1},
        {"fee": -0.1},
        {"source_id": ""},
        {"strategy_id": ""},
    ):
        payload = {
            "instrument_id": "INST-1",
            "side": "BUY",
            "quantity": 1,
            "price": 100,
            "fee": 0,
            "source_id": "src-1",
            "executed_at": "2026-12-01T10:00:00+00:00",
            "strategy_id": "STRAT-1",
        }
        payload.update(kwargs)
        with pytest.raises(ValueError, match="invalid paper-trading fill"):
            repo.record_fill(**payload)

    assert database.execute_readonly("SELECT * FROM paper_trading_fills") == []
