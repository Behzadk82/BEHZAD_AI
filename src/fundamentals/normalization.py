"""Financial statement value normalization with explicit unit and availability semantics."""
from __future__ import annotations

import math
from datetime import date, datetime, timezone


class FinancialNormalizationError(ValueError):
    pass


def _number(value, field):
    if isinstance(value, bool):
        raise FinancialNormalizationError(f"{field} must be numeric, not boolean")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise FinancialNormalizationError(f"{field} must be numeric") from exc
    if not math.isfinite(result):
        raise FinancialNormalizationError(f"{field} must be finite")
    return result


def _aware(value, field):
    if not isinstance(value, str) or not value.strip():
        raise FinancialNormalizationError(f"{field} must be an ISO-8601 timestamp")
    try:
        result = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise FinancialNormalizationError(f"{field} must be a valid ISO-8601 timestamp") from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise FinancialNormalizationError(f"{field} must include a timezone")
    return result.astimezone(timezone.utc)


def _iso_date(value, field):
    if not isinstance(value, str) or len(value) != 10:
        raise FinancialNormalizationError(f"{field} must use YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise FinancialNormalizationError(f"{field} must use a valid YYYY-MM-DD date") from exc


def normalize_financial_record(record):
    """Normalize scale only; currency conversion and concept inference are forbidden."""
    if not isinstance(record, dict):
        raise FinancialNormalizationError("record must be a dictionary")
    required = (
        "instrument_id", "source_id", "source_document_id", "source_row_id",
        "concept", "value", "currency", "unit", "scale", "frequency",
        "period_start", "period_end", "published_at", "received_at",
        "adjustment_status",
    )
    missing = [key for key in required if record.get(key) in (None, "")]
    if missing:
        raise FinancialNormalizationError("missing required fields: " + ", ".join(missing))
    for key in ("instrument_id", "source_id", "source_document_id", "source_row_id",
                "concept", "currency", "unit"):
        if not isinstance(record[key], str) or not record[key].strip():
            raise FinancialNormalizationError(f"{key} must be a non-empty string")
    scale = record["scale"]
    if isinstance(scale, bool) or not isinstance(scale, int) or scale < 1:
        raise FinancialNormalizationError("scale must be a positive integer")
    if record["frequency"] not in {"monthly", "quarterly", "semiannual", "annual", "irregular"}:
        raise FinancialNormalizationError("unsupported financial frequency")
    if record["adjustment_status"] not in {"reported", "restated", "adjusted", "unknown"}:
        raise FinancialNormalizationError("unsupported adjustment_status")
    start = _iso_date(record["period_start"], "period_start")
    end = _iso_date(record["period_end"], "period_end")
    if start > end:
        raise FinancialNormalizationError("period_start must not exceed period_end")
    published = _aware(record["published_at"], "published_at")
    received = _aware(record["received_at"], "received_at")
    value = _number(record["value"], "value")
    normalized_value = value * scale
    if not math.isfinite(normalized_value):
        raise FinancialNormalizationError("scaled financial value is non-finite")
    available = max(published, received)
    return {
        "instrument_id": record["instrument_id"].strip(),
        "source_id": record["source_id"].strip(),
        "source_document_id": record["source_document_id"].strip(),
        "source_row_id": record["source_row_id"].strip(),
        "concept": record["concept"].strip(),
        "value": value,
        "normalized_value": normalized_value,
        "currency": record["currency"].strip().upper(),
        "unit": record["unit"].strip(),
        "original_scale": scale,
        "normalized_scale": 1,
        "frequency": record["frequency"],
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "published_at": published.isoformat(),
        "received_at": received.isoformat(),
        "available_at": available.isoformat(),
        "adjustment_status": record["adjustment_status"],
        "raw_record": dict(record),
        "currency_conversion": "not_performed",
        "concept_mapping": "source_supplied_canonical_concept",
    }


__all__ = ["FinancialNormalizationError", "normalize_financial_record"]
