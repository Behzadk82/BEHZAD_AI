"""Financial period, unit, currency, restatement and publication-time validation."""
from __future__ import annotations

from datetime import date, datetime, timezone
import re


class PeriodValidationError(ValueError):
    pass


REQUIRED = (
    "period_start", "period_end", "reporting_date",
    "unit", "currency", "frequency",
)
_ALLOWED_FREQUENCIES = {"monthly", "quarterly", "semiannual", "annual", "irregular"}
_ALLOWED_ADJUSTMENTS = {"reported", "restated", "adjusted", "unknown"}


def _iso_date(value, field):
    if isinstance(value, datetime):
        raise PeriodValidationError(f"{field} must be a date, not a datetime")
    if isinstance(value, date):
        return value
    text = str(value)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise PeriodValidationError(f"{field} must use exact ISO YYYY-MM-DD format")
    try:
        parsed = date.fromisoformat(text)
    except (TypeError, ValueError) as exc:
        raise PeriodValidationError(f"{field} must use exact ISO YYYY-MM-DD format") from exc
    return parsed


def _iso_timestamp(value, field):
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise PeriodValidationError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise PeriodValidationError(f"{field} must include an explicit timezone")
    return parsed.astimezone(timezone.utc)


def validate_statement_context(context):
    if not isinstance(context, dict):
        raise PeriodValidationError("context must be a dictionary")
    missing = [key for key in REQUIRED if context.get(key) in (None, "")]
    if missing:
        raise PeriodValidationError("missing context fields: " + ", ".join(missing))

    start = _iso_date(context["period_start"], "period_start")
    end = _iso_date(context["period_end"], "period_end")
    reporting = _iso_date(context["reporting_date"], "reporting_date")
    if start > end:
        raise PeriodValidationError("period_start must not exceed period_end")
    if reporting < end:
        raise PeriodValidationError("reporting_date cannot precede period_end")

    unit = str(context["unit"]).strip()
    currency = str(context["currency"]).strip()
    if not unit or not currency:
        raise PeriodValidationError("unit and currency must be non-empty")
    if context["frequency"] not in _ALLOWED_FREQUENCIES:
        raise PeriodValidationError("unsupported frequency")

    adjustment = context.get("adjustment_status")
    if adjustment not in _ALLOWED_ADJUSTMENTS:
        raise PeriodValidationError(
            "adjustment_status must be reported/restated/adjusted/unknown"
        )

    published_at = context.get("published_at")
    received_at = context.get("received_at")
    published_utc = _iso_timestamp(published_at, "published_at") if published_at else None
    received_utc = _iso_timestamp(received_at, "received_at") if received_at else None
    if published_utc and received_utc and received_utc < published_utc:
        if not context.get("early_capture_explanation"):
            raise PeriodValidationError(
                "received_at precedes published_at; provide early_capture_explanation"
            )

    return {
        **context,
        "unit": unit,
        "currency": currency,
        "period_days": (end - start).days + 1,
        "context_status": "validated" if adjustment != "unknown" else "partial",
        "limitations": [] if adjustment != "unknown" else ["Adjustment status is unknown."],
        "publication_time_status": (
            "validated" if published_utc and received_utc else "partial"
        ),
    }
