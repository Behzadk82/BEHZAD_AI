"""Next-bar virtual fill simulation; no real orders are created or sent."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone

from .risk_limits import validate_virtual_risk_limits


def _finite(value, name, *, positive=False):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be finite numeric")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be finite numeric") from exc
    if not math.isfinite(number) or (positive and number <= 0):
        raise ValueError(f"{name} must be finite and {'positive' if positive else 'valid'}")
    return number


def simulate_virtual_rebalance(
    ledger, *, target_weights, next_bar_prices, signal_at, execution_at,
    fee_bps=0.0, slippage_bps=0.0,
    max_position_weight=1.0, min_cash_weight=0.0,
    max_turnover=2.0, source_reference="next_bar_open_simulation",
):
    if not hasattr(ledger, "snapshot") or not hasattr(ledger, "record_fill"):
        raise TypeError("ledger must be a VirtualPortfolioLedger-compatible object")
    if not isinstance(target_weights, dict) or "CASH" not in target_weights:
        raise ValueError("target_weights must include explicit CASH")
    if not isinstance(next_bar_prices, dict) or not next_bar_prices:
        raise ValueError("next_bar_prices must map every instrument to a price")
    if not isinstance(signal_at, str) or not signal_at.strip():
        raise ValueError("signal_at must be a timezone-aware ISO timestamp")
    if not isinstance(execution_at, str) or not execution_at.strip():
        raise ValueError("execution_at must be a timezone-aware ISO timestamp")
    signal_stamp = datetime.fromisoformat(signal_at.replace("Z", "+00:00"))
    stamp = datetime.fromisoformat(execution_at.replace("Z", "+00:00"))
    if signal_stamp.tzinfo is None or signal_stamp.utcoffset() is None:
        raise ValueError("signal_at timezone is required")
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError("execution_at timezone is required")
    signal_stamp = signal_stamp.astimezone(timezone.utc)
    stamp = stamp.astimezone(timezone.utc)
    if stamp <= signal_stamp:
        raise ValueError("virtual fills must execute after the signal timestamp")
    stamp = stamp.isoformat()
    signal_stamp = signal_stamp.isoformat()
    fee = _finite(fee_bps, "fee_bps")
    slippage = _finite(slippage_bps, "slippage_bps")
    if fee < 0 or fee >= 10000 or slippage < 0 or slippage >= 10000:
        raise ValueError("fee_bps and slippage_bps must be in [0,10000)")
    prices = {asset: _finite(price, f"price.{asset}", positive=True) for asset, price in next_bar_prices.items()}
    if set(target_weights) - {"CASH"} != set(prices):
        raise ValueError("target weights and next-bar price universe must match exactly")
    snapshot = ledger.snapshot()
    positions = snapshot["positions"]
    if set(positions) - set(prices):
        raise ValueError("next-bar prices are required for every current position")
    nav = snapshot["cash"] + sum(quantity * prices[asset] for asset, quantity in positions.items())
    if not math.isfinite(nav) or nav <= 0:
        raise ValueError("virtual portfolio NAV must be positive")
    current_weights = {"CASH": snapshot["cash"] / nav}
    for asset in prices:
        current_weights[asset] = positions.get(asset, 0.0) * prices[asset] / nav
    target = {}
    for asset, weight in target_weights.items():
        target[asset] = _finite(weight, f"weight.{asset}")
    if any(value < 0 for value in target.values()) or abs(sum(target.values()) - 1.0) > 1e-8:
        raise ValueError("target weights must be long-only and sum to 1")
    turnover = sum(abs(target[asset] - current_weights.get(asset, 0.0)) for asset in target) / 2.0
    gate = validate_virtual_risk_limits(
        target, max_position_weight=max_position_weight,
        min_cash_weight=min_cash_weight, max_turnover=max_turnover,
        observed_turnover=turnover,
    )
    if gate["status"] != "PASS":
        return {
            "status": "BLOCKED_BY_RISK_LIMITS",
            "risk_gate": gate,
            "portfolio_before": snapshot,
            "fills": [],
            "portfolio_after": snapshot,
            "real_order_submission": False,
        }

    planned = []
    cash = snapshot["cash"]
    simulated_positions = dict(positions)
    for asset in sorted(prices):
        current_value = simulated_positions.get(asset, 0.0) * prices[asset]
        target_value = nav * target[asset]
        delta = target_value - current_value
        if delta < -1e-8:
            base_price = prices[asset]
            execution_price = base_price * (1.0 - slippage / 10000.0)
            quantity = min(simulated_positions.get(asset, 0.0), -delta / base_price)
            notional = quantity * execution_price
            fee_amount = notional * fee / 10000.0
            planned.append({
                "instrument_id": asset, "side": "sell",
                "quantity": quantity, "price": execution_price,
                "fee": fee_amount,
            })
            cash += notional - fee_amount
            simulated_positions[asset] = max(0.0, simulated_positions.get(asset, 0.0) - quantity)
    for asset in sorted(prices):
        current_value = simulated_positions.get(asset, 0.0) * prices[asset]
        target_value = nav * target[asset]
        delta = target_value - current_value
        if delta > 1e-8:
            execution_price = prices[asset] * (1.0 + slippage / 10000.0)
            quantity = delta / execution_price
            notional = quantity * execution_price
            fee_amount = notional * fee / 10000.0
            planned.append({
                "instrument_id": asset, "side": "buy",
                "quantity": quantity, "price": execution_price,
                "fee": fee_amount,
            })
            cash -= notional + fee_amount
            simulated_positions[asset] = simulated_positions.get(asset, 0.0) + quantity
    if cash < -1e-8:
        return {
            "status": "BLOCKED_INSUFFICIENT_VIRTUAL_CASH",
            "risk_gate": gate,
            "portfolio_before": snapshot,
            "fills": [],
            "portfolio_after": snapshot,
            "real_order_submission": False,
        }
    projected_nav = cash + sum(quantity * prices[asset] for asset, quantity in simulated_positions.items())
    if not math.isfinite(projected_nav) or projected_nav <= 0:
        raise ValueError("projected virtual NAV must remain positive")
    projected_weights = {"CASH": cash / projected_nav}
    for asset in prices:
        projected_weights[asset] = simulated_positions.get(asset, 0.0) * prices[asset] / projected_nav
    projected_violations = []
    if projected_weights["CASH"] + 1e-10 < min_cash_weight:
        projected_violations.append("post_cost_minimum_cash_weight_not_met")
    for asset, weight in projected_weights.items():
        if asset != "CASH" and weight > max_position_weight + 1e-10:
            projected_violations.append(f"post_cost_max_position_weight_exceeded:{asset}")
    if projected_violations:
        return {
            "status": "BLOCKED_POST_COST_RISK_LIMITS",
            "risk_gate": {**gate, "status": "BLOCKED", "violations": projected_violations},
            "portfolio_before": snapshot,
            "fills": [],
            "portfolio_after": snapshot,
            "projected_weights": projected_weights,
            "real_order_submission": False,
        }
    canonical = json.dumps(
        {"ledger_id": snapshot["ledger_id"], "timestamp": stamp, "target_weights": target},
        sort_keys=True, separators=(",", ":"), allow_nan=False,
    )
    batch_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    fills = []
    for index, item in enumerate(planned):
        result = ledger.record_fill(
            idempotency_key=f"{batch_hash}:{index}",
            instrument_id=item["instrument_id"], side=item["side"],
            quantity=item["quantity"], price=item["price"],
            fee=item["fee"], timestamp=stamp,
            source_reference=source_reference,
        )
        fills.append(result)
    after = ledger.snapshot()
    reconciliation = ledger.reconcile()
    return {
        "status": "SIMULATED" if reconciliation["status"] == "RECONCILED" else "RECONCILIATION_REQUIRED",
        "risk_gate": gate,
        "turnover": turnover,
        "signal_at": signal_stamp,
        "execution_at": stamp,
        "execution_timing": "next_bar_open_simulation",
        "batch_hash": batch_hash,
        "fills": fills,
        "portfolio_before": snapshot,
        "portfolio_after": after,
        "projected_weights": projected_weights,
        "reconciliation": reconciliation,
        "real_order_submission": False,
        "brokerage_connection": False,
    }


__all__ = ["simulate_virtual_rebalance"]
