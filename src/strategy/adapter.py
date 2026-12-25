"""Convert validated strategy weight snapshots to next-bar backtest signals."""
from __future__ import annotations

import math
from datetime import datetime, timezone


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
        stamp = datetime.fromisoformat(signal_at.replace("Z", "+00:00"))
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError("snapshot signal_at timezone is required")
        stamp = stamp.astimezone(timezone.utc)
        if not isinstance(weights, dict) or not weights:
            raise ValueError("snapshot weights are required")
        if previous_time is not None and stamp <= previous_time:
            raise ValueError("strategy snapshots must be strictly chronological")
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(float(value)) or value < 0
            for value in weights.values()
        ):
            raise ValueError("backtest target weights must be finite non-negative numeric")
        if abs(sum(weights.values()) - 1.0) > 1e-8:
            raise ValueError("backtest target weights must sum to 1 including cash")
        output.append({"signal_at": stamp.isoformat(), "weights": dict(weights)})
        previous_time = stamp
    return {
        "signals": output,
        "execution_timing": "next_bar_open",
        "cash_instrument_required": True,
        "order_submission": False,
    }


__all__ = ["to_backtest_signals"]
