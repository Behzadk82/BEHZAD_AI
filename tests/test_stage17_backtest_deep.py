"""Stage 17 deep acceptance tests for the backtest engine, validation and storage.

Covers all public functions of ``src.backtest.engine``, ``validation`` and
``repository`` with hand-computed arithmetic, validation contracts and
regression tests for non-finite values that previously escaped validation and
surfaced as raw database or type errors.
"""
from __future__ import annotations

import math
from pathlib import Path

import pytest

from src.backtest import engine, validation
from src.backtest.repository import BacktestRepository
from src.core.database import Database

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# engine.py
# ---------------------------------------------------------------------------

def test_calculate_returns_simple_period_returns():
    assert engine.calculate_returns([100.0, 110.0, 99.0]) == [
        pytest.approx(0.1),
        pytest.approx(-0.1),
    ]


@pytest.mark.parametrize(
    "prices",
    [[100.0], [100.0, 0.0], [100.0, -5.0], [100.0, float("nan")], [100.0, float("inf")]],
)
def test_calculate_returns_rejects_invalid_series(prices):
    with pytest.raises(ValueError):
        engine.calculate_returns(prices)


def test_calculate_returns_rejects_boolean_prices():
    with pytest.raises(TypeError):
        engine.calculate_returns([100.0, True])


def test_maximum_drawdown_tracks_running_peak():
    # peak 120 -> trough 90 gives 90/120 - 1 = -0.25
    assert engine.maximum_drawdown([100.0, 120.0, 90.0, 110.0]) == pytest.approx(0.25)
    assert engine.maximum_drawdown([100.0, 100.0]) == pytest.approx(0.0)
    assert engine.maximum_drawdown([100.0, 150.0]) == pytest.approx(0.0)
    # A total loss is a defined 100% drawdown rather than an error.
    assert engine.maximum_drawdown([1.0, 0.5, 0.0]) == pytest.approx(1.0)


@pytest.mark.parametrize("equity", [[], [0.0], [-1.0, 100.0], [100.0, float("nan")]])
def test_maximum_drawdown_rejects_invalid_equity(equity):
    with pytest.raises(ValueError):
        engine.maximum_drawdown(equity)


def test_performance_metrics_hand_computed():
    metrics = engine.performance_metrics([0.1, -0.05, 0.02])
    # equity path: 1 -> 1.1 -> 1.045 -> 1.0659
    assert metrics["observations"] == 3
    assert metrics["total_return"] == pytest.approx(1.0659 - 1)
    mean = (0.1 - 0.05 + 0.02) / 3
    variance = ((0.1 - mean) ** 2 + (-0.05 - mean) ** 2 + (0.02 - mean) ** 2) / 3
    assert metrics["expectancy"] == pytest.approx(mean)
    assert metrics["annualized_volatility"] == pytest.approx(math.sqrt(variance * 252))
    assert metrics["sharpe_ratio"] == pytest.approx(mean / math.sqrt(variance) * math.sqrt(252))
    assert metrics["win_rate"] == pytest.approx(2 / 3)
    assert metrics["profit_factor"] == pytest.approx(0.12 / 0.05)
    # peak 1.1, trough 1.045 -> 5% drawdown
    assert metrics["maximum_drawdown"] == pytest.approx(0.05)
    assert metrics["recovery_factor"] == pytest.approx((1.0659 - 1) / 0.05)


def test_performance_metrics_degenerate_cases():
    flat = engine.performance_metrics([0.0, 0.0])
    assert flat["annualized_volatility"] == pytest.approx(0.0)
    assert flat["sharpe_ratio"] is None
    assert flat["profit_factor"] is None
    assert flat["maximum_drawdown"] == pytest.approx(0.0)
    assert flat["recovery_factor"] is None
    winner_only = engine.performance_metrics([0.01, 0.02])
    assert winner_only["profit_factor"] == float("inf")
    total_loss = engine.performance_metrics([-1.0])
    assert total_loss["total_return"] == pytest.approx(-1.0)
    assert total_loss["maximum_drawdown"] == pytest.approx(1.0)
    assert total_loss["annualized_return"] is None
    with pytest.raises(ValueError, match="below -100%"):
        engine.performance_metrics([-1.5])


@pytest.mark.parametrize(
    "returns,periods",
    [
        ([], 252),
        ([0.01], 0),
        ([0.01], -1),
        ([0.01], 252.0),
        ([0.01], True),
        ([float("nan")], 252),
        ([float("inf")], 252),
    ],
)
def test_performance_metrics_rejects_invalid_inputs(returns, periods):
    with pytest.raises(ValueError):
        engine.performance_metrics(returns, periods)


def test_run_backtest_hand_computed_with_costs():
    # prices -> returns 10%, -10%; signals 1 then 0 (full exit at bar 1).
    result = engine.run_backtest([100.0, 110.0, 99.0], [1.0, 0.0, 1.0], fee_bps=10, slippage_bps=5)
    cost = (10 + 5) / 10000
    assert result["observations"] == 2
    assert result["total_turnover"] == pytest.approx(2.0)
    assert result["average_turnover"] == pytest.approx(1.0)
    # bar 0: 1*0.1 - 1*cost ; bar 1: 0*(-0.1) - 1*cost
    expected = [0.1 - cost, -cost]
    compounded = (1 + expected[0]) * (1 + expected[1]) - 1
    assert result["total_return"] == pytest.approx(compounded)
    assert result["fee_bps"] == 10
    assert result["slippage_bps"] == 5
    assert result["signal_timing"].startswith("signal[i] applies")


def test_run_backtest_without_costs_matches_buy_and_hold():
    result = engine.run_backtest([100.0, 110.0], [1.0, 1.0])
    assert result["total_return"] == pytest.approx(0.1)
    assert result["total_turnover"] == pytest.approx(1.0)


@pytest.mark.parametrize(
    "prices,signals,kwargs",
    [
        ([100.0], [1.0], {}),
        ([100.0, 110.0], [1.0], {}),
        ([100.0, 0.0], [1.0, 1.0], {}),
        ([100.0, 110.0], [1.5, 1.0], {}),
        ([100.0, 110.0], [1.0, -1.5], {}),
        ([100.0, 110.0], [1.0, 1.0], {"fee_bps": -1}),
        ([100.0, 110.0], [1.0, 1.0], {"slippage_bps": -1}),
        ([100.0, 110.0], [1.0, 1.0], {"fee_bps": float("nan")}),
    ],
)
def test_run_backtest_rejects_invalid_inputs(prices, signals, kwargs):
    with pytest.raises(ValueError):
        engine.run_backtest(prices, signals, **kwargs)


def test_walk_forward_splits_layout():
    assert engine.walk_forward_splits(10, 4, 2) == [
        {"train": (0, 4), "test": (4, 6)},
        {"train": (2, 6), "test": (6, 8)},
        {"train": (4, 8), "test": (8, 10)},
    ]
    assert engine.walk_forward_splits(10, 4, 2, 3) == [
        {"train": (0, 4), "test": (4, 6)},
        {"train": (3, 7), "test": (7, 9)},
    ]
    assert engine.walk_forward_splits(5, 4, 2) == []


@pytest.mark.parametrize(
    "args",
    [
        (0, 4, 2),
        (10, 0, 2),
        (10, 4, 0),
        (10, 4, 2, 0),
        (True, 4, 2),
        (10, 4, 2, True),
        (10.0, 4, 2),
    ],
)
def test_walk_forward_rejects_invalid_sizes(args):
    with pytest.raises(ValueError):
        engine.walk_forward_splits(*args)


def test_benchmark_comparison_hand_computed():
    result = engine.benchmark_comparison([0.02, 0.01], [0.01, 0.01])
    assert result["strategy_total_return"] == pytest.approx(1.02 * 1.01 - 1)
    assert result["benchmark_total_return"] == pytest.approx(1.01 * 1.01 - 1)
    assert result["active_return_sum"] == pytest.approx(0.01)
    # active returns 0.01 and 0.0 -> mean 0.005, population variance 2.5e-5
    assert result["tracking_error"] == pytest.approx(math.sqrt(2.5e-5 * 252))
    assert result["information_ratio"] == pytest.approx(math.sqrt(252))
    identical = engine.benchmark_comparison([0.01, 0.02], [0.01, 0.02])
    assert identical["tracking_error"] == pytest.approx(0.0)
    assert identical["information_ratio"] is None


def test_benchmark_comparison_rejects_bad_series():
    with pytest.raises(ValueError):
        engine.benchmark_comparison([], [])
    with pytest.raises(ValueError):
        engine.benchmark_comparison([0.01], [0.01, 0.02])
    with pytest.raises(ValueError):
        engine.benchmark_comparison([float("nan")], [0.01])


# ---------------------------------------------------------------------------
# validation.py
# ---------------------------------------------------------------------------

def _history_rows():
    return [
        {"timestamp": "2026-01-01T00:00:00Z", "close": 100, "source_id": "s", "adjustment_policy": "raw"},
        {"timestamp": "2026-01-02T00:00:00Z", "close": 101, "source_id": "s", "adjustment_policy": "raw"},
    ]


def test_validate_market_history_accepts_clean_rows():
    assert validation.validate_market_history(_history_rows()) == {
        "valid": True,
        "observations": 2,
        "source_ids": ["s"],
        "adjustment_policy": "raw",
    }


def test_validate_market_history_reports_issue_codes():
    short = _history_rows()[:1]
    with pytest.raises(ValueError, match="at least two sourced observations"):
        validation.validate_market_history(short)
    with pytest.raises(ValueError, match="0:MISSING_CLOSE"):
        validation.validate_market_history(
            [{**_history_rows()[0], "close": None}, _history_rows()[1]]
        )
    with pytest.raises(ValueError, match="1:INVALID_TIMESTAMP"):
        validation.validate_market_history(
            [_history_rows()[0], {**_history_rows()[1], "timestamp": "not-a-date"}]
        )
    with pytest.raises(ValueError, match="1:NON_MONOTONIC_TIMESTAMP"):
        validation.validate_market_history(
            [_history_rows()[0], {**_history_rows()[1], "timestamp": "2026-01-01T00:00:00Z"}]
        )
    with pytest.raises(ValueError, match="1:INVALID_CLOSE"):
        validation.validate_market_history(
            [_history_rows()[0], {**_history_rows()[1], "close": float("nan")}]
        )
    with pytest.raises(ValueError, match="mixed adjustment policies"):
        validation.validate_market_history(
            [_history_rows()[0], {**_history_rows()[1], "adjustment_policy": "adjusted"}]
        )
    # Regression: non-mapping rows raised AttributeError instead of a ValueError.
    with pytest.raises(ValueError, match="0:INVALID_ROW"):
        validation.validate_market_history([None, None])


def test_validate_signal_timing_rejects_look_ahead():
    assert validation.validate_signal_timing(
        "2026-01-01T09:00:00Z", "2026-01-01T09:01:00Z"
    ) is True
    with pytest.raises(ValueError, match="look-ahead risk"):
        validation.validate_signal_timing("2026-01-01T09:00:00Z", "2026-01-01T09:00:00Z")
    with pytest.raises(ValueError, match="look-ahead risk"):
        validation.validate_signal_timing("2026-01-01T10:00:00Z", "2026-01-01T09:00:00Z")


def test_perturbation_scenarios_scale_both_costs():
    calls = []

    def fake_engine(prices, signals, fee_bps, slippage_bps):
        calls.append((prices, signals, fee_bps, slippage_bps))
        return fee_bps + slippage_bps

    scenarios = validation.perturbation_scenarios([1.0, 2.0], [1.0, 0.0], fake_engine, 10.0, 5.0)
    assert [row["fee_multiplier"] for row in scenarios] == [1, 1.5, 2]
    assert [row["result"] for row in scenarios] == [pytest.approx(15.0), pytest.approx(22.5), pytest.approx(30.0)]
    assert calls[1] == ([1.0, 2.0], [1.0, 0.0], 15.0, 7.5)


def test_validate_historical_universe_counts_distinct_entities():
    snapshot = [
        {"instrument_id": "A", "valid_from": "2026-01-01", "source_id": "s1"},
        {"instrument_id": "A", "valid_from": "2026-06-01", "source_id": "s2"},
        {"instrument_id": "B", "valid_from": "2026-01-01", "source_id": "s1"},
    ]
    assert validation.validate_historical_universe(snapshot) == {
        "valid": True,
        "instrument_count": 2,
        "source_count": 2,
    }
    with pytest.raises(ValueError, match="historical universe snapshot required"):
        validation.validate_historical_universe([])
    with pytest.raises(ValueError, match="each universe row needs"):
        validation.validate_historical_universe([{"instrument_id": "A", "valid_from": "2026-01-01"}])
    # Regression: a non-mapping row raised AttributeError.
    with pytest.raises(ValueError, match="each universe row needs"):
        validation.validate_historical_universe([None])


def test_parameter_sensitivity_records_each_parameter_set():
    result = validation.parameter_sensitivity(
        [{"window": 5}, {"window": 10}], lambda params: {"score": params["window"] / 10}
    )
    assert [row["parameters"] for row in result] == [{"window": 5}, {"window": 10}]
    assert [row["metrics"]["score"] for row in result] == [pytest.approx(0.5), pytest.approx(1.0)]
    with pytest.raises(ValueError, match="parameter_sets required"):
        validation.parameter_sensitivity([], lambda params: {})
    with pytest.raises(TypeError, match="each parameter set must be a dict"):
        validation.parameter_sensitivity([("window", 5)], lambda params: {})


# ---------------------------------------------------------------------------
# repository.py
# ---------------------------------------------------------------------------

@pytest.fixture()
def repository(tmp_path):
    database = Database(tmp_path / "backtest_deep.sqlite3")
    database.initialize(ROOT / "database" / "schema")
    return BacktestRepository(database), database


def test_repository_saves_run_and_fill(repository):
    repo, database = repository
    repo.save_run(
        "STRAT-1", "src-1", "2026-01-01", "2026-06-30", "DAILY", "adjusted",
        10.0, 5.0, {"sharpe": 1.2}, {"valid": True},
    )
    receipt = repo.record_fill(
        "INST-1", "SELL", 10, 100.5, 0.5, "src-1", "2026-12-01T10:00:00+00:00", "STRAT-1"
    )
    assert receipt == {"recorded": True, "paper_only": True}
    run = database.execute_readonly("SELECT * FROM backtest_runs")[0]
    assert run["fee_bps"] == pytest.approx(10.0)
    assert run["metrics_json"] == '{"sharpe": 1.2}'
    fill = database.execute_readonly("SELECT * FROM paper_trading_fills")[0]
    assert fill["side"] == "SELL"
    assert fill["quantity"] == pytest.approx(10.0)


@pytest.mark.parametrize("fee,slip", [(float("nan"), 0), (0, float("inf")), (-1, 0), (0, -1), (True, 0)])
def test_save_run_rejects_non_finite_or_negative_costs(repository, fee, slip):
    """Regression: NaN costs reached SQLite and failed as raw IntegrityError."""
    repo, database = repository
    with pytest.raises(ValueError, match="finite non-negative costs"):
        repo.save_run("S", "src", "2026-01-01", "2026-02-01", "DAILY", "raw", fee, slip, {}, {})
    assert database.execute_readonly("SELECT * FROM backtest_runs") == []


@pytest.mark.parametrize(
    "quantity,price,fee",
    [
        (float("nan"), 100, 0),
        (float("inf"), 100, 0),
        (1, float("nan"), 0),
        (1, 100, float("nan")),
        (True, 100, 0),
        ("abc", 100, 0),
    ],
)
def test_record_fill_rejects_non_finite_numbers(repository, quantity, price, fee):
    """Regression: NaN quantity passed validation and failed at the NOT NULL constraint."""
    repo, database = repository
    with pytest.raises(ValueError, match="invalid paper-trading fill"):
        repo.record_fill(
            "INST-1", "BUY", quantity, price, fee, "src-1", "2026-12-01T10:00:00+00:00", "STRAT-1"
        )
    assert database.execute_readonly("SELECT * FROM paper_trading_fills") == []


def test_repository_validates_required_metadata(repository):
    repo, database = repository
    with pytest.raises(ValueError, match="required"):
        repo.save_run("", "src", "2026-01-01", "2026-02-01", "DAILY", "raw", 0, 0, {}, {})
    with pytest.raises(ValueError, match="invalid data range"):
        repo.save_run("S", "src", "2026-02-01", "2026-01-01", "DAILY", "raw", 0, 0, {}, {})
    with pytest.raises(ValueError, match="invalid paper-trading fill"):
        repo.record_fill("I", "HOLD", 1, 100, 0, "s", "2026-12-01T00:00:00Z", "S")
    assert database.execute_readonly("SELECT * FROM backtest_runs") == []
    assert database.execute_readonly("SELECT * FROM paper_trading_fills") == []
