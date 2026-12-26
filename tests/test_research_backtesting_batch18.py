import pytest

from src.backtesting.corporate_actions import apply_explicit_price_adjustments
from src.backtesting.engine import run_research_backtest
from src.backtesting.execution_model import estimate_research_cost
from src.backtesting.report import build_backtest_report


def make_bars():
    times = [
        "2026-01-01T10:00:00Z",
        "2026-01-02T10:00:00Z",
        "2026-01-03T10:00:00Z",
        "2026-01-04T10:00:00Z",
    ]
    prices = {
        "A": [100, 110, 121, 133.1],
        "B": [100, 100, 100, 110],
    }
    return [
        {
            "instrument_id": instrument,
            "source_id": "fixture-source",
            "timestamp": stamp,
            "open": prices[instrument][index],
            "close": prices[instrument][index],
            "price_basis": "raw",
        }
        for instrument in ("A", "B")
        for index, stamp in enumerate(times)
    ]


def test_cost_model_requires_explicit_finite_cost_assumptions():
    result = estimate_research_cost(
        notional=10000, turnover=1.0,
        fee_bps=10, slippage_bps=5, impact_bps=2,
    )
    assert result["total_cost_bps"] == 17
    assert result["cost_amount"] == pytest.approx(17)
    assert result["real_order_submission"] is False
    with pytest.raises(ValueError):
        estimate_research_cost(
            notional=10000, turnover=1, fee_bps=float("nan"), slippage_bps=0
        )


def test_backtest_executes_signals_on_next_bar_and_accounts_for_costs():
    signals = [
        {"signal_at": "2026-01-01T10:00:00Z", "weights": {"A": 1.0, "B": 0.0}},
        {"signal_at": "2026-01-02T10:00:00Z", "weights": {"A": 0.0, "B": 1.0}},
    ]
    result = run_research_backtest(
        make_bars(), signals, initial_nav=10000,
        fee_bps=10, slippage_bps=5,
    )
    assert result["status"] == "COMPLETED_RESEARCH_SIMULATION"
    assert result["trade_count"] == 2
    assert result["trades"][0]["signal_at"] == "2026-01-01T10:00:00+00:00"
    assert result["trades"][0]["executed_at"] == "2026-01-02T10:00:00+00:00"
    assert result["trades"][0]["order_submitted"] is False
    assert result["total_transaction_costs"] > 0
    assert result["final_nav"] > result["initial_nav"]
    assert result["lookahead_guard"] is True
    assert result["brokerage_connection"] is False
    assert len(result["input_manifest_hash"]) == 64
    assert result["source_ids"] == ["fixture-source"]


def test_backtest_rejects_last_two_signals_future_execution_and_invalid_weights():
    bars = make_bars()
    with pytest.raises(ValueError, match="complete next-bar"):
        run_research_backtest(
            bars, [{"signal_at": "2026-01-03T10:00:00Z", "weights": {"A": 1, "B": 0}}],
        )
    with pytest.raises(ValueError, match="sum to 1"):
        run_research_backtest(
            bars, [{"signal_at": "2026-01-01T10:00:00Z", "weights": {"A": 1, "B": 1}}],
        )
    with pytest.raises(ValueError, match="short positions"):
        run_research_backtest(
            bars, [{"signal_at": "2026-01-01T10:00:00Z", "weights": {"A": 1.1, "B": -0.1}}],
        )


def test_backtest_adjusted_prices_require_declared_method_and_source():
    bars = make_bars()
    adjusted = [
        {**bar, "price_basis": "adjusted", "adjustment_method": "multiply_pre_effective_prices",
         "adjustment_source_reference": "corporate-actions-source-v1"}
        for bar in bars
    ]
    with pytest.raises(ValueError, match="adjusted prices require"):
        run_research_backtest(adjusted, [], price_basis="adjusted")
    result = run_research_backtest(
        adjusted, [], price_basis="adjusted",
        adjustment_method="multiply_pre_effective_prices",
        adjustment_source_reference="corporate-actions-source-v1",
    )
    assert result["price_basis"] == "adjusted"


def test_corporate_action_adjustment_requires_complete_coverage_and_provenance():
    records = [{
        "instrument_id": "A", "timestamp": "2026-01-01T10:00:00Z",
        "open": 100, "high": 110, "low": 90, "close": 105,
        "volume": 1000, "price_basis": "raw",
    }]
    action = {
        "action_id": "split-1", "instrument_id": "A",
        "action_type": "split", "effective_at": "2026-01-02T00:00:00Z",
        "price_factor": 0.5, "published_at": "2026-01-01T08:00:00Z",
        "received_at": "2026-01-01T08:05:00Z",
        "processed_at": "2026-01-01T08:10:00Z",
        "source_reference": "official-action-doc-1",
    }
    with pytest.raises(ValueError, match="coverage must be explicitly confirmed"):
        apply_explicit_price_adjustments(
            records, [action], as_of="2026-01-03T00:00:00Z",
            factor_convention="multiply_pre_effective_prices",
        )
    result = apply_explicit_price_adjustments(
        records, [action], as_of="2026-01-03T00:00:00Z",
        factor_convention="multiply_pre_effective_prices",
        coverage_confirmed=True, action_coverage_reference="complete-action-feed-v1",
    )
    adjusted = result["records"][0]
    assert adjusted["open"] == 50
    assert adjusted["close"] == pytest.approx(52.5)
    assert adjusted["volume"] == 1000
    assert adjusted["volume_adjustment"] == "not_performed"
    assert adjusted["adjustment_source_reference"] == "complete-action-feed-v1"
    assert result["missing_action_data_inferred"] is False


def test_backtest_report_preserves_assumptions_and_aligned_benchmark():
    result = run_research_backtest(
        make_bars(),
        [{"signal_at": "2026-01-01T10:00:00Z", "weights": {"A": 0.5, "B": 0.5}}],
        initial_nav=10000,
    )
    report = build_backtest_report(result, benchmark_returns=[0.01, 0.02])
    assert report["benchmark_comparison"] == "ALIGNED"
    assert report["assumptions"]["short_selling"] is False
    assert report["assumptions"]["real_orders"] is False
    with pytest.raises(ValueError, match="align"):
        build_backtest_report(result, benchmark_returns=[0.01])
