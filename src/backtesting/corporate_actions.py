"""Explicit, provenance-backed corporate-action price adjustment."""
from __future__ import annotations

import math
from datetime import datetime, timezone


def _aware(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be timezone-aware ISO-8601")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name} timezone is required")
    return parsed.astimezone(timezone.utc)


def apply_explicit_price_adjustments(
    records, actions, *, as_of, factor_convention,
    coverage_confirmed=False, action_coverage_reference=None,
):
    if not isinstance(records, list) or not records or not isinstance(actions, list):
        raise ValueError("non-empty records and an action list are required")
    if coverage_confirmed is not True:
        raise ValueError("complete corporate-action coverage must be explicitly confirmed")
    if not isinstance(action_coverage_reference, str) or not action_coverage_reference.strip():
        raise ValueError("corporate-action coverage reference is required")
    if factor_convention not in {"multiply_pre_effective_prices", "divide_pre_effective_prices"}:
        raise ValueError("factor_convention must be explicitly declared")
    cutoff = _aware(as_of, "as_of")
    validated = []
    for index, action in enumerate(actions):
        if not isinstance(action, dict):
            raise ValueError(f"actions[{index}] must be a mapping")
        if action.get("action_type") not in {"split", "dividend", "rights", "bonus", "other"}:
            raise ValueError(f"actions[{index}] action_type is invalid")
        instrument = action.get("instrument_id")
        if not isinstance(instrument, str) or not instrument.strip():
            raise ValueError(f"actions[{index}] instrument_id is required")
        factor = action.get("price_factor")
        if isinstance(factor, bool):
            raise ValueError("price_factor must be finite and positive")
        try:
            factor = float(factor)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("price_factor must be finite and positive") from exc
        if not math.isfinite(factor) or factor <= 0:
            raise ValueError("price_factor must be finite and positive")
        if not isinstance(action.get("action_id"), str) or not action["action_id"].strip():
            raise ValueError("corporate action action_id is required")
        if not isinstance(action.get("source_reference"), str) or not action["source_reference"].strip():
            raise ValueError("corporate action source_reference is required")
        effective = _aware(action.get("effective_at"), "effective_at")
        available_times = [
            _aware(action[field], field)
            for field in ("published_at", "received_at", "processed_at")
            if action.get(field) is not None
        ]
        if not available_times:
            raise ValueError("corporate action availability timestamps are required")
        available_at = max(available_times)
        if effective <= cutoff and available_at <= cutoff:
            validated.append({**action, "price_factor": factor, "_effective": effective, "_available": available_at})
    output = []
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValueError(f"records[{index}] must be a mapping")
        if record.get("price_basis") != "raw":
            raise ValueError("only raw price records can be adjusted")
        instrument = record.get("instrument_id")
        if not isinstance(instrument, str) or not instrument.strip():
            raise ValueError("record instrument_id is required")
        observed = _aware(record.get("timestamp"), "record.timestamp")
        adjusted = dict(record)
        applied = []
        multiplier = 1.0
        for action in validated:
            if action["instrument_id"] == instrument and observed < action["_effective"]:
                factor = action["price_factor"]
                multiplier *= factor if factor_convention == "multiply_pre_effective_prices" else 1.0 / factor
                applied.append(action)
        for field in ("open", "high", "low", "close"):
            if field in adjusted:
                value = adjusted[field]
                if isinstance(value, bool):
                    raise ValueError(f"{field} must be finite numeric")
                number = float(value)
                if not math.isfinite(number) or number <= 0:
                    raise ValueError(f"{field} must be finite and positive")
                adjusted_value = number * multiplier
                if not math.isfinite(adjusted_value) or adjusted_value <= 0:
                    raise ValueError(f"{field} adjustment overflowed")
                adjusted[field] = adjusted_value
        adjusted.update({
            "price_basis": "adjusted",
            "adjustment_method": factor_convention,
            "adjustment_factor": multiplier,
            "adjustment_action_ids": [item.get("action_id") for item in applied],
            "adjustment_source_references": sorted({item["source_reference"] for item in applied}),
            "volume_adjustment": "not_performed",
            "adjustment_as_of": cutoff.isoformat(),
            "action_coverage_reference": action_coverage_reference,
            "adjustment_source_reference": action_coverage_reference,
        })
        output.append(adjusted)
    return {
        "records": output,
        "applied_action_count": sum(len(item["adjustment_action_ids"]) for item in output),
        "factor_convention": factor_convention,
        "as_of": cutoff.isoformat(),
        "price_basis": "adjusted",
        "volume_adjustment": "not_performed",
        "missing_action_data_inferred": False,
        "coverage_confirmed": True,
        "action_coverage_reference": action_coverage_reference,
    }


__all__ = ["apply_explicit_price_adjustments"]
