"""Validated research strategy signal contract with model/data lineage."""
from __future__ import annotations

from datetime import datetime, timezone


def _aware(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a timezone-aware ISO timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name} timezone is required")
    return parsed.astimezone(timezone.utc)


def validate_strategy_signal(signal):
    if not isinstance(signal, dict):
        raise ValueError("strategy signal must be a mapping")
    for field in (
        "signal_id", "strategy_id", "instrument_id", "model_id",
        "model_version", "dataset_hash", "feature_schema_hash", "source_id",
    ):
        if not isinstance(signal.get(field), str) or not signal[field].strip():
            raise ValueError(f"{field} is required")
    if signal.get("side") not in {"long", "flat"}:
        raise ValueError("signal side must be long or flat")
    confidence = signal.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise ValueError("confidence must be finite numeric")
    if not 0 <= float(confidence) <= 1:
        raise ValueError("confidence must be in [0,1]")
    if not __import__("math").isfinite(float(confidence)):
        raise ValueError("confidence must be finite")
    generated = _aware(signal.get("generated_at"), "generated_at")
    available = _aware(signal.get("available_at"), "available_at")
    if available < generated:
        raise ValueError("signal cannot be available before it was generated")
    for field in ("dataset_hash", "feature_schema_hash"):
        value = signal[field]
        if len(value) != 64 or any(char not in "0123456789abcdefABCDEF" for char in value):
            raise ValueError(f"{field} must be a SHA-256 digest")
    return {
        **signal,
        "confidence": float(confidence),
        "generated_at": generated.isoformat(),
        "available_at": available.isoformat(),
        "signal_contract": "research_strategy_signal_v1",
        "order_submission": False,
    }


__all__ = ["validate_strategy_signal"]
