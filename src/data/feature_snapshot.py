"""Point-in-time feature snapshot selection with explicit availability timestamps."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone


_TIME_FIELDS = ("published_at", "observed_at", "received_at", "processed_at")


def _aware(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a timezone-aware ISO timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name} timezone is required")
    return parsed.astimezone(timezone.utc)


def select_point_in_time_records(records, *, as_of, identity_fields=("instrument_id", "feature_name")):
    if not isinstance(records, list):
        raise ValueError("records must be a list")
    cutoff = _aware(as_of, "as_of")
    if not isinstance(identity_fields, (list, tuple)) or not identity_fields or any(
        not isinstance(field, str) or not field.strip() for field in identity_fields
    ):
        raise ValueError("identity_fields must be a non-empty list of field names")
    grouped, excluded, quarantine = {}, [], []
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            quarantine.append({"record_index": index, "reason": "record_not_object"})
            continue
        times = []
        try:
            for field in _TIME_FIELDS:
                if record.get(field) is not None:
                    times.append((field, _aware(record[field], field)))
            if not times:
                raise ValueError("availability_timestamp_missing")
        except ValueError as exc:
            quarantine.append({"record_index": index, "reason": str(exc)})
            continue
        available_at = max(value for _, value in times)
        if available_at > cutoff:
            excluded.append({"record_index": index, "reason": "not_available_as_of"})
            continue
        try:
            json.dumps(record, ensure_ascii=False, sort_keys=True, allow_nan=False)
        except (TypeError, ValueError):
            quarantine.append({"record_index": index, "reason": "record_not_finite_json"})
            continue
        key = tuple(record.get(field) for field in identity_fields)
        if any(value is None or value == "" or isinstance(value, (dict, list)) for value in key):
            quarantine.append({"record_index": index, "reason": "identity_fields_missing"})
            continue
        item = {**record, "available_at": available_at.isoformat()}
        grouped.setdefault(key, []).append((available_at, index, item))
    selected, conflicts = [], []
    for key, items in grouped.items():
        latest_time = max(item[0] for item in items)
        latest = [item for item in items if item[0] == latest_time]
        hashes = {
            item[2].get("payload_hash") or hashlib.sha256(json.dumps(
                item[2], sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                allow_nan=False
            ).encode("utf-8")).hexdigest()
            for item in latest
        }
        if len(hashes) > 1:
            conflicts.append({"identity": key, "available_at": latest_time.isoformat(), "record_indices": [item[1] for item in latest]})
            continue
        selected.append(latest[-1][2])
    selected.sort(key=lambda item: tuple(str(item.get(field)) for field in identity_fields))
    body = {
        "as_of": cutoff.isoformat(),
        "identity_fields": list(identity_fields),
        "records": selected,
        "excluded_count": len(excluded),
        "quarantined_count": len(quarantine),
        "conflict_count": len(conflicts),
    }
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {
        **body,
        "snapshot_hash": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "status": "BLOCKED" if quarantine or conflicts else "READY",
        "future_records_used": False,
        "imputation_performed": False,
        "excluded": excluded,
        "quarantine": quarantine,
        "conflicts": conflicts,
    }


__all__ = ["select_point_in_time_records"]
