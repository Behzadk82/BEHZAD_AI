"""Explicit research-only execution cost model; never submits orders."""
from __future__ import annotations

import math


def _finite_nonnegative(value, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be finite numeric")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be finite numeric") from exc
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return number


def estimate_research_cost(
    *, notional, turnover, fee_bps, slippage_bps, impact_bps=0.0,
):
    amount = _finite_nonnegative(notional, "notional")
    churn = _finite_nonnegative(turnover, "turnover")
    fee = _finite_nonnegative(fee_bps, "fee_bps")
    slippage = _finite_nonnegative(slippage_bps, "slippage_bps")
    impact = _finite_nonnegative(impact_bps, "impact_bps")
    if churn > 2.0 + 1e-9:
        raise ValueError("long-only fully-invested turnover must not exceed 2")
    total_bps = fee + slippage + impact
    cost_fraction = churn * total_bps / 10000.0
    if cost_fraction >= 1:
        raise ValueError("estimated transaction cost would consume the full portfolio value")
    return {
        "notional": amount,
        "turnover": churn,
        "fee_bps": fee,
        "slippage_bps": slippage,
        "impact_bps": impact,
        "total_cost_bps": total_bps,
        "cost_fraction": cost_fraction,
        "cost_amount": amount * cost_fraction,
        "model": "explicit_user_supplied_bps",
        "real_order_submission": False,
    }


__all__ = ["estimate_research_cost"]
