"""Timestamp-aligned event study over source-backed market return observations."""
from __future__ import annotations

import math
from bisect import bisect_left
from datetime import datetime, timezone


def _aware(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _number(value, field):
    if isinstance(value, bool):
        raise ValueError(f"{field} must be numeric, not boolean")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field} must be finite")
    return result


def event_study_by_timestamp(
    observations,
    events,
    *,
    instrument_id,
    before=5,
    after=5,
):
    """Align each event to the first market observation at/after its timestamp."""
    if not isinstance(instrument_id, str) or not instrument_id.strip():
        raise ValueError("instrument_id must be a stable non-empty identity")
    for value, name in ((before, "before"), (after, "after")):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer")
    if isinstance(observations, (str, bytes)) or isinstance(events, (str, bytes)):
        raise ValueError("observations and events must be sequences")
    try:
        rows, event_rows = list(observations), list(events)
    except TypeError as exc:
        raise ValueError("observations and events must be sequences") from exc
    if not rows:
        raise ValueError("at least one market observation is required")

    normalized = []
    previous = None
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"observations[{index}] must be a mapping")
        stamp = _aware(row.get("observed_at"), f"observations[{index}].observed_at")
        if previous is not None and stamp <= previous:
            raise ValueError("market observations must be strictly chronological")
        previous = stamp
        asset = _number(row.get("asset_return"), f"observations[{index}].asset_return")
        benchmark = _number(row.get("benchmark_return"), f"observations[{index}].benchmark_return")
        normalized.append({
            "observed_at": stamp,
            "abnormal_return": asset - benchmark,
        })

    timestamps = [row["observed_at"] for row in normalized]
    results = []
    for index, event in enumerate(event_rows):
        if not isinstance(event, dict):
            raise ValueError(f"events[{index}] must be a mapping")
        event_id = event.get("event_id")
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValueError(f"events[{index}].event_id is required")
        event_time = _aware(event.get("timestamp"), f"events[{index}].timestamp")
        matched_index = bisect_left(timestamps, event_time)
        if matched_index >= len(timestamps):
            results.append({
                "event_id": event_id,
                "status": "no_market_observation_after_event",
                "event_timestamp": event_time.isoformat(),
                "instrument_id": instrument_id.strip(),
                "car": None,
                "observations_used": 0,
            })
            continue
        start = max(0, matched_index - before)
        end = min(len(normalized), matched_index + after + 1)
        window = normalized[start:end]
        values = [row["abnormal_return"] for row in window]
        results.append({
            "event_id": event_id,
            "status": "complete" if start == matched_index-before and end == matched_index+after+1 else "partial_window",
            "instrument_id": instrument_id.strip(),
            "event_timestamp": event_time.isoformat(),
            "matched_observed_at": timestamps[matched_index].isoformat(),
            "matched_observation_index": matched_index,
            "start_index": start,
            "end_index": end - 1,
            "abnormal_returns": values,
            "car": sum(values),
            "observations_used": len(values),
            "requested_before": before,
            "requested_after": after,
            "alignment_policy": "first_observation_at_or_after_event",
        })
    return {
        "instrument_id": instrument_id.strip(),
        "method": "timestamp_aligned_market_model_event_study",
        "results": results,
        "event_count": len(results),
        "matched_event_count": sum(item["status"] != "no_market_observation_after_event" for item in results),
        "timezone": "UTC",
        "limitations": [
            "Market and benchmark returns must already be aligned to the same observation calendar.",
            "The event-to-observation alignment rule is explicit and does not infer exchange sessions.",
            "No causal event attribution is claimed from abnormal-return association alone.",
        ],
    }


__all__ = ["event_study_by_timestamp"]
