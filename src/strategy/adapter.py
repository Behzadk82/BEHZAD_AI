"""Convert validated strategy weight snapshots to next-bar backtest signals."""
from __future__ import annotations


def to_backtest_signals(snapshots):
    if not isinstance(snapshots, list):
        raise ValueError("snapshots must be a list")
    output = []
    previous_time = None
    for index, snapshot in enumerate(snapshots):
        if not isinstance(snapshot, dict):
            raise ValueError(f"snapshots[{index}] must be a mapping")
        signal_at = snapshot.get("signal_at")
        weights = snapshot.get("weights")
        if not isinstance(signal_at, str) or not signal_at.strip():
            raise ValueError("snapshot signal_at is required")
        if not isinstance(weights, dict) or not weights:
            raise ValueError("snapshot weights are required")
        if previous_time is not None and signal_at <= previous_time:
            raise ValueError("strategy snapshots must be strictly chronological")
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0 for value in weights.values()):
            raise ValueError("backtest target weights must be non-negative numeric")
        if abs(sum(weights.values()) - 1.0) > 1e-8:
            raise ValueError("backtest target weights must sum to 1 including cash")
        output.append({"signal_at": signal_at, "weights": dict(weights)})
        previous_time = signal_at
    return {
        "signals": output,
        "execution_timing": "next_bar_open",
        "cash_instrument_required": True,
        "order_submission": False,
    }


__all__ = ["to_backtest_signals"]
