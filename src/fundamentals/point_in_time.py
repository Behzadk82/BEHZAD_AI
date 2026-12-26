"""Point-in-time financial statement selection and feature construction."""
from __future__ import annotations

from datetime import datetime, timezone

from .normalization import normalize_financial_record, FinancialNormalizationError


def _as_of(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("as_of must be a timezone-aware ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("as_of must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("as_of must include a timezone")
    return parsed.astimezone(timezone.utc)


def select_point_in_time_records(records, *, as_of, instrument_id=None):
    """Select the latest version of each statement-period key available at as_of."""
    cutoff = _as_of(as_of)
    if isinstance(records, (str, bytes)):
        raise ValueError("records must be a sequence of financial records")
    try:
        raw_records = list(records)
    except TypeError as exc:
        raise ValueError("records must be a sequence of financial records") from exc
    normalized, excluded_future, excluded_instrument = [], [], []
    for index, record in enumerate(raw_records):
        try:
            item = normalize_financial_record(record)
        except FinancialNormalizationError as exc:
            raise FinancialNormalizationError(f"records[{index}]: {exc}") from exc
        if instrument_id is not None and item["instrument_id"] != instrument_id:
            excluded_instrument.append(item["source_row_id"])
            continue
        available = datetime.fromisoformat(item["available_at"])
        if available > cutoff:
            excluded_future.append(item["source_row_id"])
            continue
        normalized.append(item)

    groups = {}
    for item in normalized:
        key = (
            item["instrument_id"], item["concept"], item["period_start"],
            item["period_end"], item["currency"], item["unit"], item["frequency"],
        )
        groups.setdefault(key, []).append(item)

    selected, conflicts, superseded = [], [], []
    for key, versions in groups.items():
        latest_time = max(datetime.fromisoformat(item["available_at"]) for item in versions)
        latest = [item for item in versions if datetime.fromisoformat(item["available_at"]) == latest_time]
        values = {item["normalized_value"] for item in latest}
        if len(values) > 1:
            conflicts.append({
                "key": key,
                "available_at": latest_time.isoformat(),
                "source_row_ids": sorted(item["source_row_id"] for item in latest),
                "reason": "conflicting_values_at_same_availability_time",
            })
            superseded.extend(item["source_row_id"] for item in versions
                              if item not in latest)
            continue
        chosen = sorted(latest, key=lambda item: (item["source_document_id"], item["source_row_id"]))[0]
        selected.append(chosen)
        superseded.extend(item["source_row_id"] for item in versions if item is not chosen)

    selected.sort(key=lambda item: (
        item["concept"], item["period_end"], item["frequency"],
        item["currency"], item["unit"],
    ))
    return {
        "as_of": cutoff.isoformat(),
        "instrument_id": instrument_id,
        "selected_records": selected,
        "selected_count": len(selected),
        "excluded_future_source_rows": sorted(excluded_future),
        "excluded_other_instrument_rows": sorted(excluded_instrument),
        "superseded_source_rows": sorted(superseded),
        "conflicts": conflicts,
        "point_in_time_guard": True,
        "selection_policy": "latest_available_version_per_concept_period_unit",
    }


def build_point_in_time_features(records, *, as_of, instrument_id, max_age_days=None):
    if not isinstance(instrument_id, str) or not instrument_id.strip():
        raise ValueError("instrument_id must be a non-empty stable identity")
    if max_age_days is not None and (
        isinstance(max_age_days, bool) or not isinstance(max_age_days, int) or max_age_days < 0
    ):
        raise ValueError("max_age_days must be a non-negative integer")
    selected = select_point_in_time_records(
        records, as_of=as_of, instrument_id=instrument_id.strip()
    )
    cutoff = datetime.fromisoformat(selected["as_of"])
    latest_by_concept = {}
    for item in selected["selected_records"]:
        key = (item["concept"], item["frequency"], item["currency"], item["unit"])
        current = latest_by_concept.get(key)
        candidate_key = (item["period_end"], item["available_at"])
        current_key = (current["period_end"], current["available_at"]) if current else None
        if current is None or candidate_key > current_key:
            latest_by_concept[key] = item

    features, metadata, stale = {}, {}, []
    for key, item in sorted(latest_by_concept.items()):
        feature_name = "__".join(key)
        age_days = (cutoff - datetime.fromisoformat(item["available_at"])).days
        details = {
            "period_start": item["period_start"],
            "period_end": item["period_end"],
            "published_at": item["published_at"],
            "received_at": item["received_at"],
            "available_at": item["available_at"],
            "source_id": item["source_id"],
            "source_document_id": item["source_document_id"],
            "source_row_id": item["source_row_id"],
            "currency": item["currency"],
            "unit": item["unit"],
            "frequency": item["frequency"],
            "adjustment_status": item["adjustment_status"],
            "age_days_since_available": age_days,
        }
        if max_age_days is not None and age_days > max_age_days:
            stale.append({"feature": feature_name, **details})
            continue
        features[feature_name] = item["normalized_value"]
        metadata[feature_name] = details
    return {
        "instrument_id": instrument_id.strip(),
        "as_of": cutoff.isoformat(),
        "features": features,
        "feature_metadata": metadata,
        "stale_features": stale,
        "feature_count": len(features),
        "point_in_time_guard": True,
        "future_records_excluded": selected["excluded_future_source_rows"],
        "conflicts": selected["conflicts"],
        "source_status": "source_linked" if metadata else "awaiting_eligible_records",
        "currency_conversion": "not_performed",
    }


__all__ = ["select_point_in_time_records", "build_point_in_time_features"]
