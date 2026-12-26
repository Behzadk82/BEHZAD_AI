"""Fail-closed risk limits for virtual portfolio rebalance simulations."""
from __future__ import annotations

import math


def validate_virtual_risk_limits(
    target_weights, *, max_position_weight=1.0,
    min_cash_weight=0.0, max_turnover=2.0, observed_turnover=0.0,
):
    if not isinstance(target_weights, dict) or "CASH" not in target_weights:
        raise ValueError("target_weights must include explicit CASH")
    weights = {}
    for asset, value in target_weights.items():
        if not isinstance(asset, str) or not asset.strip():
            raise ValueError("asset identifiers must be non-empty strings")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value < 0:
            raise ValueError(f"weight.{asset} must be finite and non-negative")
        weights[asset] = float(value)
    if abs(sum(weights.values()) - 1.0) > 1e-8:
        raise ValueError("target weights must sum to 1")
    for name, value in (
        ("max_position_weight", max_position_weight),
        ("min_cash_weight", min_cash_weight),
        ("max_turnover", max_turnover),
        ("observed_turnover", observed_turnover),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value < 0:
            raise ValueError(f"{name} must be finite and non-negative")
    if max_position_weight > 1 or min_cash_weight > 1 or max_turnover > 2:
        raise ValueError("risk limit is outside supported bounds")
    violations = []
    for asset, weight in weights.items():
        if asset != "CASH" and weight > max_position_weight + 1e-10:
            violations.append(f"max_position_weight_exceeded:{asset}")
    if weights["CASH"] + 1e-10 < min_cash_weight:
        violations.append("minimum_cash_weight_not_met")
    if observed_turnover > max_turnover + 1e-10:
        violations.append("maximum_turnover_exceeded")
    return {
        "status": "PASS" if not violations else "BLOCKED",
        "violations": violations,
        "target_weights": weights,
        "observed_turnover": float(observed_turnover),
        "risk_limits_enforced": True,
    }


__all__ = ["validate_virtual_risk_limits"]
