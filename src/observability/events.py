"""Structured operational event envelopes with recursive secret redaction."""
from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from datetime import datetime, timezone


_SECRET_FRAGMENTS = (
    "password", "passwd", "token", "secret", "api_key", "apikey",
    "authorization", "cookie", "private_key", "client_secret",
)
_BEARER = re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/-]+=*")
_KEY_VALUE = re.compile(r"(?i)(api[_-]?key|access[_-]?token|password|client[_-]?secret)\s*[:=]\s*[^\s,;]+")


def redact_sensitive(value, *, key=None):
    if key is not None and any(fragment in str(key).lower() for fragment in _SECRET_FRAGMENTS):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(name): redact_sensitive(item, key=name) for name, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_sensitive(item) for item in value]
    if isinstance(value, str):
        return _KEY_VALUE.sub(lambda match: f"{match.group(1)}=[REDACTED]", _BEARER.sub("Bearer [REDACTED]", value))
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)


def build_operational_event(
    *, event_name, component, severity="INFO", status="observed",
    timestamp=None, trace_id=None, duration_ms=None, details=None, tags=None,
):
    for name, value in (("event_name", event_name), ("component", component), ("status", status)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} is required")
    if severity not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ValueError("severity is invalid")
    if timestamp is None:
        stamp = datetime.now(timezone.utc)
    else:
        if not isinstance(timestamp, str):
            raise ValueError("timestamp must be a timezone-aware ISO timestamp")
        stamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError("timestamp timezone is required")
        stamp = stamp.astimezone(timezone.utc)
    if duration_ms is not None:
        if isinstance(duration_ms, bool) or not isinstance(duration_ms, (int, float)) or duration_ms < 0:
            raise ValueError("duration_ms must be non-negative numeric")
        if not math.isfinite(float(duration_ms)):
            raise ValueError("duration_ms must be finite")
    if details is not None and not isinstance(details, dict):
        raise ValueError("details must be a mapping")
    if tags is not None and not isinstance(tags, dict):
        raise ValueError("tags must be a mapping")
    if trace_id is not None and (not isinstance(trace_id, str) or not trace_id.strip()):
        raise ValueError("trace_id must be a non-empty string when supplied")
    body = {
        "event_id": str(uuid.uuid4()),
        "event_name": event_name,
        "component": component,
        "severity": severity,
        "status": status,
        "timestamp": stamp.isoformat(),
        "trace_id": trace_id or str(uuid.uuid4()),
        "duration_ms": float(duration_ms) if duration_ms is not None else None,
        "details": redact_sensitive(details or {}),
        "tags": redact_sensitive(tags or {}),
    }
    encoded = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {**body, "event_hash": hashlib.sha256(encoded.encode("utf-8")).hexdigest()}


__all__ = ["redact_sensitive", "build_operational_event"]
