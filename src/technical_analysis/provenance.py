"""Strict input provenance and per-output lineage for Stage 03."""
from __future__ import annotations
import hashlib
import json
from datetime import date, datetime
from typing import Any
from .catalog import OUTPUT_CAPABILITY_IDS

class TechnicalProvenanceError(ValueError):
    pass


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _nonblank(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TechnicalProvenanceError(f"{name} must be a non-empty string")
    return value.strip()


def _parse_date_or_datetime(value: Any, name: str):
    if not isinstance(value, str) or not value.strip():
        raise TechnicalProvenanceError(f"{name} must be an ISO date or datetime string")
    raw = value.strip()
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        try:
            return date.fromisoformat(raw)
        except ValueError as exc:
            raise TechnicalProvenanceError(f"{name} must be ISO-8601") from exc


def validate_provenance(provenance: dict) -> dict:
    if not isinstance(provenance, dict):
        raise TechnicalProvenanceError("provenance must be a dictionary")
    data_id = _nonblank(provenance.get("data_id"), "data_id")
    source_id = _nonblank(provenance.get("source_id"), "source_id")
    source_timestamp = _nonblank(provenance.get("source_timestamp"), "source_timestamp")
    ts = _parse_date_or_datetime(source_timestamp, "source_timestamp")
    if not isinstance(ts, datetime) or ts.tzinfo is None or ts.utcoffset() is None:
        raise TechnicalProvenanceError("source_timestamp must include a timezone offset")
    period = provenance.get("input_period")
    if not isinstance(period, dict):
        raise TechnicalProvenanceError("input_period must contain start and end")
    start = _nonblank(period.get("start"), "input_period.start")
    end = _nonblank(period.get("end"), "input_period.end")
    parsed_start = _parse_date_or_datetime(start, "input_period.start")
    parsed_end = _parse_date_or_datetime(end, "input_period.end")
    if parsed_start > parsed_end:
        raise TechnicalProvenanceError("input_period.start must not exceed input_period.end")
    status = provenance.get("source_status", "provided_unverified")
    allowed = {"provided_unverified", "test_fixture", "awaiting_source"}
    if status not in allowed:
        raise TechnicalProvenanceError(f"source_status must be one of {sorted(allowed)}")
    out = {
        "data_id": data_id,
        "source_id": source_id,
        "source_timestamp": ts.isoformat(),
        "input_period": {"start": start, "end": end},
        "source_status": status,
    }
    if provenance.get("source_name") is not None:
        out["source_name"] = _nonblank(provenance["source_name"], "source_name")
    if provenance.get("notes") is not None:
        out["notes"] = _nonblank(provenance["notes"], "notes")
    return out


def input_data_hash(open_, high, low, close, volume=None) -> str:
    payload = {"open": list(open_), "high": list(high), "low": list(low), "close": list(close), "volume": None if volume is None else list(volume)}
    return hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()


def attach_output_lineage(result: dict, provenance: dict, timeframe: str, input_hash: str) -> dict:
    if not isinstance(result, dict):
        raise TechnicalProvenanceError("analysis result must be a dictionary")
    if not isinstance(timeframe, str) or not timeframe.strip():
        raise TechnicalProvenanceError("timeframe is required for lineage")
    lineage = {
        **provenance,
        "timeframe": timeframe.strip(),
        "input_hash": input_hash,
        "lineage_status": "traceable_input_provenance",
    }
    output_lineage = {}
    for key, value in result.items():
        capability_id = OUTPUT_CAPABILITY_IDS.get(key)
        if capability_id is None:
            continue
        output_hash = hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()
        output_lineage[key] = {
            "capability_id": capability_id,
            "data_id": provenance["data_id"],
            "source_id": provenance["source_id"],
            "source_timestamp": provenance["source_timestamp"],
            "input_period": dict(provenance["input_period"]),
            "timeframe": timeframe.strip(),
            "input_hash": input_hash,
            "output_hash": output_hash,
            "source_status": provenance["source_status"],
        }
    missing = sorted(set(OUTPUT_CAPABILITY_IDS) & set(result) - set(output_lineage))
    if missing:
        raise TechnicalProvenanceError(f"outputs missing capability lineage: {missing}")
    result["lineage"] = lineage
    result["output_lineage"] = output_lineage
    return result
