"""Long-only hysteresis strategy rules and deterministic target-weight snapshots."""
from __future__ import annotations

from datetime import datetime

from .contracts import validate_strategy_signal


def build_strategy_weight_snapshots(
    signals, *, universe, cash_instrument_id="CASH",
    entry_threshold=0.65, exit_threshold=0.45,
    max_positions=10, max_weight=1.0, as_of=None,
):
    if not isinstance(signals, list):
        raise ValueError("signals must be a list")
    if not isinstance(universe, (list, tuple)) or not universe or any(
        not isinstance(item, str) or not item.strip() for item in universe
    ) or len(set(universe)) != len(universe):
        raise ValueError("universe must contain unique non-empty instrument IDs")
    if cash_instrument_id not in universe:
        raise ValueError("universe must include the declared cash instrument")
    if isinstance(max_positions, bool) or not isinstance(max_positions, int) or max_positions < 1:
        raise ValueError("max_positions must be a positive integer")
    for name, value in (("entry_threshold", entry_threshold), ("exit_threshold", exit_threshold), ("max_weight", max_weight)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be numeric")
        if not 0 <= float(value) <= 1:
            raise ValueError(f"{name} must be in [0,1]")
    if exit_threshold > entry_threshold or max_weight <= 0:
        raise ValueError("threshold hysteresis and positive max_weight are required")
    cutoff = None
    if as_of is not None:
        cutoff = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
        if cutoff.tzinfo is None or cutoff.utcoffset() is None:
            raise ValueError("as_of timezone is required")

    validated, excluded = [], []
    seen = set()
    for signal in signals:
        item = validate_strategy_signal(signal)
        if item["instrument_id"] not in universe or item["instrument_id"] == cash_instrument_id:
            raise ValueError("signal instrument must belong to the non-cash strategy universe")
        key = (item["available_at"], item["instrument_id"])
        if key in seen:
            raise ValueError("duplicate signal for instrument and availability timestamp")
        seen.add(key)
        available = datetime.fromisoformat(item["available_at"])
        if cutoff is not None and available > cutoff:
            excluded.append(item["signal_id"])
        else:
            validated.append(item)
    validated.sort(key=lambda item: (item["available_at"], item["instrument_id"], item["signal_id"]))

    active = {}
    snapshots = []
    grouped = {}
    for item in validated:
        grouped.setdefault(item["available_at"], []).append(item)
    for available_at, batch in sorted(grouped.items()):
        for signal in batch:
            instrument = signal["instrument_id"]
            confidence = signal["confidence"]
            if signal["side"] == "flat" or (
                instrument in active and confidence < float(exit_threshold)
            ):
                active.pop(instrument, None)
            elif signal["side"] == "long" and (
                confidence >= float(entry_threshold)
                or (instrument in active and confidence >= float(exit_threshold))
            ):
                active[instrument] = {
                    "confidence": confidence,
                    "model_id": signal["model_id"],
                    "model_version": signal["model_version"],
                    "strategy_id": signal["strategy_id"],
                    "signal_id": signal["signal_id"],
                }
        ranked = sorted(
            active.items(),
            key=lambda item: (-item[1]["confidence"], item[0]),
        )[:max_positions]
        active = dict(ranked)
        weights = {instrument: 0.0 for instrument in universe}
        if ranked:
            each = min(1.0 / len(ranked), float(max_weight))
            for instrument, _ in ranked:
                weights[instrument] = each
        weights[cash_instrument_id] = 1.0 - sum(weights.values())
        snapshots.append({
            "signal_at": available_at,
            "weights": weights,
            "active_instruments": [item[0] for item in ranked],
            "active_count": len(ranked),
            "cash_weight": weights[cash_instrument_id],
            "strategy_lineage": {
                instrument: dict(metadata) for instrument, metadata in ranked
            },
            "future_signals_used": False,
        })
    return {
        "status": "READY",
        "snapshots": snapshots,
        "excluded_future_signal_ids": excluded,
        "signal_count": len(validated),
        "universe": list(universe),
        "cash_instrument_id": cash_instrument_id,
        "long_only": True,
        "leverage": False,
        "order_submission": False,
    }


__all__ = ["build_strategy_weight_snapshots"]
