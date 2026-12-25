"""Deterministic source scheduling plans; no timers or network calls."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .source_catalog import validate_source_definition


def _aware(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a timezone-aware ISO timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name} timezone is required")
    return parsed.astimezone(timezone.utc)


def plan_source_schedule(definitions, *, last_attempts=None, now=None, max_due=20):
    if not isinstance(definitions, list):
        raise ValueError("definitions must be a list")
    if isinstance(max_due, bool) or not isinstance(max_due, int) or max_due < 1:
        raise ValueError("max_due must be a positive integer")
    current = _aware(now, "now") if now is not None else datetime.now(timezone.utc)
    if last_attempts is not None and not isinstance(last_attempts, dict):
        raise ValueError("last_attempts must be a mapping")
    last_attempts = last_attempts or {}
    planned = []
    seen_sources = set()
    for definition in definitions:
        source = validate_source_definition(definition)
        source_id = source["source_id"]
        if source_id in seen_sources:
            raise ValueError(f"duplicate source definition: {source_id}")
        seen_sources.add(source_id)
        last = last_attempts.get(source_id)
        if last is None:
            due_at = current
            reason = "never_attempted"
        else:
            last_time = _aware(last, f"last_attempts.{source_id}")
            due_at = last_time + timedelta(seconds=float(source["min_interval_seconds"]))
            reason = "minimum_interval_elapsed" if due_at <= current else "minimum_interval_not_elapsed"
        planned.append({
            "source_id": source_id,
            "due_at": due_at.isoformat(),
            "is_due": due_at <= current,
            "reason": reason,
            "max_requests_per_cycle": source["max_requests_per_cycle"],
            "max_response_bytes": source["max_response_bytes"],
            "max_records_per_cycle": source["max_records_per_cycle"],
            "network_call_performed": False,
        })
    planned.sort(key=lambda item: (not item["is_due"], item["due_at"], item["source_id"]))
    all_due = [item for item in planned if item["is_due"]]
    due = all_due[:max_due]
    return {
        "status": "planned",
        "planned_source_count": len(planned),
        "eligible_due_source_count": len(all_due),
        "due_source_count": len(due),
        "deferred_source_count": len(planned) - len(due),
        "items": due,
        "deferred": [item for item in planned if item not in due],
        "network_calls": 0,
    }


__all__ = ["plan_source_schedule"]
