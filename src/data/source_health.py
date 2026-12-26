"""Source health and freshness metrics from recorded observations only."""
from __future__ import annotations

import math
from datetime import datetime, timezone


def _aware(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a timezone-aware ISO timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name} timezone is required")
    return parsed.astimezone(timezone.utc)


def assess_source_health(observations, *, now=None, freshness_sla_hours=None):
    if not isinstance(observations, list):
        raise ValueError("observations must be a list")
    current = _aware(now, "now") if now is not None else datetime.now(timezone.utc)
    if freshness_sla_hours is not None and (
        isinstance(freshness_sla_hours, bool)
        or not isinstance(freshness_sla_hours, (int, float))
        or not math.isfinite(float(freshness_sla_hours))
        or freshness_sla_hours <= 0
    ):
        raise ValueError("freshness_sla_hours must be positive or null")
    if not observations:
        return {
            "status": "unknown", "attempt_count": 0, "success_count": 0,
            "success_rate": None, "p50_latency_ms": None,
            "freshness_hours": None, "last_success_at": None,
            "reason": "no_observations",
        }
    successes, latencies, observed_times = [], [], []
    for index, item in enumerate(observations):
        if not isinstance(item, dict):
            raise ValueError(f"observations[{index}] must be a mapping")
        if item.get("status") in {"success", "captured", "completed"}:
            successes.append(item)
        latency = item.get("latency_ms")
        if latency is not None:
            if isinstance(latency, bool) or not isinstance(latency, (int, float)) or not math.isfinite(float(latency)) or latency < 0:
                raise ValueError(f"observations[{index}].latency_ms must be finite and non-negative")
            latencies.append(float(latency))
        observed_at = item.get("observed_at") or item.get("fetched_at")
        if observed_at:
            observed_times.append(_aware(observed_at, f"observations[{index}].observed_at"))
    success_rate = len(successes) / len(observations)
    latest = max(observed_times) if observed_times else None
    freshness = max(0.0, (current - latest).total_seconds() / 3600.0) if latest else None
    ordered = sorted(latencies)
    p50 = None
    if ordered:
        mid = len(ordered) // 2
        p50 = ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
    if success_rate == 0:
        status = "failed"
    elif freshness_sla_hours is not None and freshness is not None and freshness > freshness_sla_hours:
        status = "stale"
    elif success_rate < 0.8:
        status = "degraded"
    elif freshness is None:
        status = "unknown"
    else:
        status = "healthy"
    last_success = max(
        (_aware(item.get("observed_at") or item.get("fetched_at"), "last_success_at")
         for item in successes if item.get("observed_at") or item.get("fetched_at")),
        default=None,
    )
    return {
        "status": status,
        "attempt_count": len(observations),
        "success_count": len(successes),
        "success_rate": success_rate,
        "p50_latency_ms": p50,
        "freshness_hours": freshness,
        "last_success_at": last_success.isoformat() if last_success else None,
        "reason": None if status == "healthy" else f"source_health_{status}",
    }


__all__ = ["assess_source_health"]
