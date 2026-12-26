"""Research-only backtesting; no broker or exchange order execution."""
from .engine import run_research_backtest
from .execution_model import estimate_research_cost
from .corporate_actions import apply_explicit_price_adjustments
from .report import build_backtest_report

__all__ = [
    "run_research_backtest", "estimate_research_cost",
    "apply_explicit_price_adjustments", "build_backtest_report",
]
