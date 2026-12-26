"""Research backtest report with explicit assumptions and cost/risk decomposition."""
from __future__ import annotations

import math


def build_backtest_report(result, *, benchmark_returns=None):
    if not isinstance(result, dict) or result.get("status") != "COMPLETED_RESEARCH_SIMULATION":
        raise ValueError("completed research simulation result is required")
    returns = result.get("period_returns")
    if not isinstance(returns, list) or not returns:
        raise ValueError("backtest period returns are required")
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) for value in returns):
        raise ValueError("backtest returns must be finite numeric")
    benchmark = None
    if benchmark_returns is not None:
        if not isinstance(benchmark_returns, list) or len(benchmark_returns) != len(returns):
            raise ValueError("benchmark returns must align with backtest periods")
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) for value in benchmark_returns):
            raise ValueError("benchmark returns must be finite numeric")
        benchmark = [float(value) for value in benchmark_returns]
    mean_return = sum(returns) / len(returns)
    relative = (
        [float(returns[index]) - benchmark[index] for index in range(len(returns))]
        if benchmark is not None else None
    )
    try:
        from src.risk.engine import risk_report
        risk_metrics = risk_report(
            returns,
            equity=[item["nav"] for item in result.get("equity_curve", [])],
            periods_per_year=result.get("periods_per_year", 252),
        )
    except ValueError:
        risk_metrics = {"status": "INSUFFICIENT_OR_INVALID_RISK_SAMPLE"}
    return {
        "risk_metrics": risk_metrics,
        "summary": {
            key: result.get(key) for key in (
                "initial_nav", "final_nav", "total_return", "annualized_return",
                "annualized_volatility", "maximum_drawdown", "total_transaction_costs",
                "trade_count", "period_count", "price_basis", "periods_per_year",
                "input_manifest_hash", "source_ids", "execution_timing",
            )
        },
        "period_mean_return": mean_return,
        "benchmark_active_return_series": relative,
        "benchmark_comparison": "ALIGNED" if benchmark is not None else "NOT_PROVIDED",
        "assumptions": {
            "execution": "next_bar_open",
            "fee_slippage_impact": "explicit_user_supplied_basis_points",
            "short_selling": False,
            "leverage": False,
            "corporate_actions": result.get("adjustment_method") or "raw_prices_no_adjustment",
            "real_orders": False,
        },
        "scope": "research_backtest_only",
        "order_submission": False,
    }


__all__ = ["build_backtest_report"]
