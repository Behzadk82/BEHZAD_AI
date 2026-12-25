"""Readiness aggregation from explicit component health observations."""
from __future__ import annotations

from datetime import datetime, timezone
from .events import redact_sensitive


_ALLOWED = {"HEALTHY", "DEGRADED", "UNAVAILABLE", "UNKNOWN"}


def evaluate_component_readiness(components, *, required_components, observed_at=None):
    if not isinstance(components, dict):
        raise ValueError("components must be a mapping")
    if not isinstance(required_components, (list, tuple)) or not required_components or any(
        not isinstance(item, str) or not item.strip() for item in required_components
    ):
        raise ValueError("required_components must be a list of component names")
    if len(set(required_components)) != len(required_components):
        raise ValueError("required_components must be unique")
    stamp = datetime.now(timezone.utc)
    if observed_at is not None:
        if not isinstance(observed_at, str):
            raise ValueError("observed_at must be a timezone-aware ISO timestamp")
        stamp = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError("observed_at timezone is required")
        stamp = stamp.astimezone(timezone.utc)
    normalized = {}
    for name, item in components.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("component names must be non-empty strings")
        status = item.get("status") if isinstance(item, dict) else item
        if status not in _ALLOWED:
            raise ValueError(f"component status for {name} is invalid")
        critical = item.get("critical", name in required_components) if isinstance(item, dict) else name in required_components
        if not isinstance(critical, bool):
            raise ValueError(f"component critical flag for {name} must be boolean")
        normalized[name] = {
            "status": status,
            "critical": critical,
            "detail": redact_sensitive(item.get("detail")) if isinstance(item, dict) else None,
        }
    missing = [name for name in required_components if name not in normalized]
    unavailable = [
        name for name in required_components
        if name in normalized and normalized[name]["status"] == "UNAVAILABLE"
    ]
    degraded = [
        name for name in required_components
        if name in normalized and normalized[name]["status"] in {"DEGRADED", "UNKNOWN"}
    ]
    if missing or unavailable:
        status = "NOT_READY"
    elif degraded:
        status = "DEGRADED"
    else:
        status = "READY"
    return {
        "status": status,
        "observed_at": stamp.isoformat(),
        "components": normalized,
        "required_components": list(required_components),
        "missing_required_components": missing,
        "unavailable_required_components": unavailable,
        "degraded_required_components": degraded,
        "live_probe_performed": False,
        "persistence": "disabled",
    }


__all__ = ["evaluate_component_readiness"]
