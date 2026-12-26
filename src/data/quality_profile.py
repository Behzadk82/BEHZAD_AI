"""Multi-dimensional data-quality profiling with explicit row quarantine."""
from __future__ import annotations

import math
from datetime import datetime, timezone


def _timestamp(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name}_missing")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{name}_invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name}_timezone_missing")
    return parsed.astimezone(timezone.utc)


def assess_data_quality(
    records, *, required_fields, key_fields=("instrument_id", "observed_at"),
    numeric_fields=("open", "high", "low", "close", "volume"),
    now=None, freshness_sla_hours=None, minimum_completeness=0.98,
):
    if not isinstance(records, list):
        raise ValueError("records must be a list")
    if not isinstance(required_fields, (list, tuple)) or not required_fields or any(
        not isinstance(field, str) or not field.strip() for field in required_fields
    ):
        raise ValueError("required_fields must be a non-empty list of field names")
    if not isinstance(key_fields, (list, tuple)) or not key_fields or any(
        not isinstance(field, str) or not field.strip() for field in key_fields
    ):
        raise ValueError("key_fields must be a non-empty list of field names")
    if not isinstance(numeric_fields, (list, tuple)) or any(
        not isinstance(field, str) or not field.strip() for field in numeric_fields
    ):
        raise ValueError("numeric_fields must be a list of field names")
    if len(records) > 100000:
        raise ValueError("records exceeds the 100000-row quality profiling limit")
    if isinstance(minimum_completeness, bool) or not isinstance(minimum_completeness, (int, float)) or not 0 <= minimum_completeness <= 1:
        raise ValueError("minimum_completeness must be in [0, 1]")
    current = _timestamp(now, "now") if now is not None else datetime.now(timezone.utc)
    if freshness_sla_hours is not None and (
        isinstance(freshness_sla_hours, bool) or not isinstance(freshness_sla_hours, (int, float))
        or not math.isfinite(float(freshness_sla_hours)) or freshness_sla_hours <= 0
    ):
        raise ValueError("freshness_sla_hours must be positive or null")

    staged, quarantined = [], []
    seen = set()
    observed_by_instrument = {}
    complete_cells = 0
    total_cells = len(records) * len(required_fields)
    valid_numeric_cells = 0
    total_numeric_cells = len(records) * len(numeric_fields)
    lineage_rows = 0
    timestamp_rows = 0
    freshness_values = []

    for index, record in enumerate(records):
        issues = []
        if not isinstance(record, dict):
            quarantined.append({"record_index": index, "reason_codes": ["record_not_object"], "raw_record": record})
            continue
        missing = [field for field in required_fields if record.get(field) is None or record.get(field) == ""]
        complete_cells += len(required_fields) - len(missing)
        if missing:
            issues.extend(f"required_field_missing:{field}" for field in missing)
        key = tuple(record.get(field) for field in key_fields)
        if any(value is None or value == "" for value in key):
            issues.append("identity_or_time_key_missing")
        elif any(isinstance(value, (dict, list)) for value in key):
            issues.append("identity_or_time_key_invalid_type")
        elif key in seen:
            issues.append("duplicate_record_key")
        else:
            seen.add(key)
        instrument = record.get("instrument_id")
        if not isinstance(instrument, str) or not instrument.strip():
            issues.append("stable_instrument_identity_missing")
            instrument = None
        try:
            observed = _timestamp(record.get("observed_at"), "observed_at")
            timestamp_rows += 1
            if observed > current:
                issues.append("observed_at_in_future")
            if freshness_sla_hours is not None:
                age = (current - observed).total_seconds() / 3600.0
                freshness_values.append(max(0.0, age))
                if age > freshness_sla_hours:
                    issues.append("record_stale")
            previous = observed_by_instrument.get(instrument)
            if previous is not None and observed < previous:
                issues.append("instrument_time_regression")
            if instrument:
                observed_by_instrument[instrument] = max(previous, observed) if previous else observed
        except ValueError as exc:
            issues.append(str(exc))
        for field in numeric_fields:
            value = record.get(field)
            if value is None:
                continue
            if isinstance(value, bool):
                issues.append(f"numeric_boolean:{field}")
                continue
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError):
                issues.append(f"numeric_invalid:{field}")
                continue
            if not math.isfinite(number):
                issues.append(f"numeric_non_finite:{field}")
                continue
            valid_numeric_cells += 1
        high, low = record.get("high"), record.get("low")
        try:
            if high is not None and low is not None and float(high) < float(low):
                issues.append("high_below_low")
            for name in ("open", "close"):
                value = record.get(name)
                if value is not None and high is not None and float(value) > float(high):
                    issues.append(f"{name}_above_high")
                if value is not None and low is not None and float(value) < float(low):
                    issues.append(f"{name}_below_low")
        except (TypeError, ValueError, OverflowError):
            pass
        if record.get("source_id") and (
            record.get("raw_hash") or record.get("capture_hash") or record.get("payload_hash")
        ):
            lineage_rows += 1
        else:
            issues.append("source_lineage_incomplete")
        if issues:
            quarantined.append({
                "record_index": index,
                "reason_codes": sorted(set(issues)),
                "raw_record": record,
            })
        else:
            staged.append(record)

    completeness = complete_cells / total_cells if total_cells else 0.0
    numeric_validity = valid_numeric_cells / total_numeric_cells if total_numeric_cells else 1.0
    lineage_rate = lineage_rows / len(records) if records else 0.0
    timestamp_rate = timestamp_rows / len(records) if records else 0.0
    accepted = bool(records) and not quarantined and completeness >= minimum_completeness
    return {
        "status": "ACCEPTED" if accepted else "BLOCKED",
        "record_count": len(records),
        "staged_count": len(staged),
        "quarantined_count": len(quarantined),
        "dimensions": {
            "completeness": completeness,
            "numeric_validity": numeric_validity,
            "timestamp_validity": timestamp_rate,
            "lineage_completeness": lineage_rate,
            "freshness_max_age_hours": max(freshness_values) if freshness_values else None,
        },
        "quarantine": quarantined,
        "staged_records": staged,
        "minimum_completeness": minimum_completeness,
        "records_dropped_silently": False,
    }


__all__ = ["assess_data_quality"]
