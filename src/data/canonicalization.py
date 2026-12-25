"""Explicit financial value normalization without currency conversion."""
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


def normalize_financial_value(
    amount, *, currency, unit, scale, period_start, period_end,
    published_at=None, received_at=None, processed_at=None,
    source_id=None, source_document_id=None,
):
    if isinstance(amount, bool) or isinstance(scale, bool):
        raise ValueError("amount and scale must be finite numeric")
    try:
        numeric = float(amount)
        multiplier = float(scale)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("amount and scale must be finite numeric") from exc
    if not math.isfinite(numeric) or not math.isfinite(multiplier) or multiplier <= 0:
        raise ValueError("amount and positive scale must be finite")
    if not isinstance(currency, str) or not currency.strip():
        raise ValueError("currency is required; conversion is not inferred")
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError("unit is required")
    start = _aware(period_start, "period_start")
    end = _aware(period_end, "period_end")
    if end < start:
        raise ValueError("period_end must not precede period_start")
    availability = []
    for name, value in (
        ("published_at", published_at),
        ("received_at", received_at),
        ("processed_at", processed_at),
    ):
        if value is not None:
            availability.append((name, _aware(value, name)))
    if not availability:
        raise ValueError("at least one availability timestamp is required")
    available_at = max(item[1] for item in availability)
    normalized_amount = numeric * multiplier
    if not math.isfinite(normalized_amount):
        raise ValueError("normalized amount overflowed finite numeric range")
    return {
        "original_amount": numeric,
        "normalized_amount": normalized_amount,
        "currency": currency.strip(),
        "unit": unit.strip(),
        "scale": multiplier,
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "published_at": next((item.isoformat() for name, item in availability if name == "published_at"), None),
        "received_at": next((item.isoformat() for name, item in availability if name == "received_at"), None),
        "processed_at": next((item.isoformat() for name, item in availability if name == "processed_at"), None),
        "available_at": available_at.isoformat(),
        "source_id": source_id,
        "source_document_id": source_document_id,
        "currency_conversion": "not_performed",
    }


__all__ = ["normalize_financial_value"]
