"""Strict report source provenance validation and canonical hashing."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json


def _parse_aware_timestamp(value):
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timezone is required")
    return parsed.astimezone(timezone.utc)


def validate_provenance(sources):
    if not isinstance(sources, list):
        raise TypeError("sources must be a list")
    issues = []
    for index, source in enumerate(sources):
        if not isinstance(source, dict):
            issues.append(f"{index}:INVALID_SOURCE_RECORD")
            continue
        for key in ("source_id", "retrieved_at", "data_timestamp", "query_or_record_ref"):
            value = source.get(key)
            if not isinstance(value, str) or not value.strip():
                issues.append(f"{index}:MISSING_{key}")
        for key in ("retrieved_at", "data_timestamp"):
            value = source.get(key)
            if not isinstance(value, str) or not value.strip():
                continue
            try:
                _parse_aware_timestamp(value)
            except (TypeError, ValueError):
                issues.append(f"{index}:INVALID_{key}")
    return {"valid": not issues, "issues": issues, "source_count": len(sources)}


def canonical_hash(value):
    raw = json.dumps(
        value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
