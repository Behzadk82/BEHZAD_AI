"""Strict input contracts for the unified research-analysis path."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

class ResearchInputError(ValueError):
    """Raised when a research input cannot be safely interpreted."""

def parse_aware_timestamp(value: Any, field: str = "timestamp") -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ResearchInputError(f"{field} must be a timezone-aware ISO-8601 string")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ResearchInputError(f"{field} must be valid ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ResearchInputError(f"{field} must include a timezone; timezone is never inferred")
    return parsed.astimezone(timezone.utc)

def validate_research_identity(instrument_id: Any) -> str:
    if not isinstance(instrument_id, str) or not instrument_id.strip():
        raise ResearchInputError("instrument_id must be a stable non-empty identity")
    return instrument_id.strip()

def validate_market_bars(bars: Any, *, instrument_id: str, as_of: str) -> list[dict]:
    if isinstance(bars, (str, bytes)):
        raise ResearchInputError("bars must be a sequence of canonical market records")
    try:
        rows = list(bars)
    except TypeError as exc:
        raise ResearchInputError("bars must be a sequence") from exc
    if len(rows) < 3:
        raise ResearchInputError("at least three canonical market bars are required")
    cutoff = parse_aware_timestamp(as_of, "as_of")
    normalized, previous = [], None
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ResearchInputError(f"bars[{index}] must be an object")
        if validate_research_identity(row.get("instrument_id")) != instrument_id:
            raise ResearchInputError(f"bars[{index}] instrument identity mismatch")
        observed = parse_aware_timestamp(row.get("observed_at"), f"bars[{index}].observed_at")
        if observed > cutoff:
            raise ResearchInputError(f"bars[{index}] occurs after the requested as_of cutoff")
        if previous is not None and observed <= previous:
            raise ResearchInputError("market bars must be strictly chronological")
        previous = observed
        normalized.append(dict(row))
    return normalized

def validate_optional_identity(payload: Any, *, instrument_id: str, field: str) -> dict | None:
    if payload is None:
        return None
    if not isinstance(payload, dict):
        raise ResearchInputError(f"{field} must be an object")
    found = payload.get("instrument_id")
    if found is not None and found != instrument_id:
        raise ResearchInputError(f"{field} instrument identity mismatch")
    return dict(payload)
