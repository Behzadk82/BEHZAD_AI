from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
from typing import Any
import re


class DataContractError(ValueError):
    pass


def _number(value, field):
    if isinstance(value, bool):
        raise DataContractError(f"{field}: boolean is not numeric")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise DataContractError(f"{field}: invalid numeric value") from exc
    if not isfinite(result):
        raise DataContractError(f"{field}: non-finite numeric value")
    return result


def _date(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        text = str(int(value))
        if len(text) == 8 and text.isdigit():
            return text
        raise DataContractError("date: unsupported numeric date format")
    text = str(value).strip()
    if not text:
        return None
    if re.fullmatch(r"\d{8}", text):
        return text
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise DataContractError("date: timezone is unspecified")
        return parsed.astimezone(timezone.utc).isoformat()
    except ValueError:
        raise DataContractError("date: unrecognized date format")


def validate_observation(kind: str, payload: Any):
    if not isinstance(payload, dict):
        return {
            "valid": False,
            "issues": [{
                "code": "invalid_payload_type",
                "severity": "error",
                "field": None,
            }],
            "normalized": None,
        }

    issues = []
    normalized = dict(payload)

    date_keys = (
        "dEven", "date", "time", "timestamp",
        "observed_at", "published_at",
    )

    for key in date_keys:
        if key in payload and payload[key] is not None:
            try:
                _date(payload[key])
            except DataContractError:
                issues.append({
                    "code": "invalid_or_ambiguous_date",
                    "severity": "warning",
                    "field": key,
                })

    numeric_fields = {
        "quote": (
            "pClosing", "pDrCotVal", "pMax", "pMin",
            "pFirst", "qTotTran5J", "qTotCap", "zTotTran",
        ),
        "daily_history": (
            "pClosing", "pDrCotVal", "pMax", "pMin",
            "pFirst", "qTotTran5J", "qTotCap",
        ),
        "instrument_info": (
            "zTitad", "floatShares",
        ),
        "client_type": (
            "buy_I_Volume", "buy_N_Volume",
            "sell_I_Volume", "sell_N_Volume",
            "buy_CountI", "buy_CountN",
            "sell_CountI", "sell_CountN",
        ),
        "shareholders": (
            "shares", "sharePercent", "percentage",
        ),
    }

    for field in numeric_fields.get(kind, ()):
        if field not in payload or payload[field] is None:
            continue
        try:
            value = _number(payload[field], field)
            if field in {
                "qTotTran5J", "qTotCap", "zTotTran",
                "zTitad", "floatShares", "shares",
                "buy_I_Volume", "buy_N_Volume",
                "sell_I_Volume", "sell_N_Volume",
            } and value < 0:
                raise DataContractError(f"{field}: negative value")
        except DataContractError:
            issues.append({
                "code": "invalid_numeric_field",
                "severity": "error",
                "field": field,
            })

    if kind in ("quote", "daily_history"):
        high = payload.get("pMax")
        low = payload.get("pMin")
        close = payload.get("pClosing")
        try:
            if high is not None and low is not None:
                if _number(high, "pMax") < _number(low, "pMin"):
                    raise DataContractError("high below low")
            if close is not None:
                close_value = _number(close, "pClosing")
                if close_value < 0:
                    raise DataContractError("negative close")
        except DataContractError:
            issues.append({
                "code": "invalid_price_relationship",
                "severity": "error",
                "field": "OHLC",
            })

    return {
        "valid": not any(x["severity"] == "error" for x in issues),
        "issues": issues,
        "normalized": normalized,
        "transformations_applied": [],
        "missing_values_fabricated": False,
        "raw_payload_preserved": True,
    }


def validate_source_result(source_id, task, result):
    issues = []
    if not isinstance(source_id, str) or not source_id.strip():
        issues.append("missing_source_id")
    if not isinstance(task, str) or not task.strip():
        issues.append("missing_task")
    if result is None:
        issues.append("empty_source_response")
    elif isinstance(result, dict):
        if not result:
            issues.append("empty_source_object")
    elif isinstance(result, (list, tuple)):
        if not result:
            issues.append("empty_source_collection")
    else:
        issues.append("unsupported_source_response_type")

    return {
        "valid": not issues,
        "issues": issues,
        "source_id": source_id,
        "task": task,
    }


def validate_instrument_identity(row):
    if not isinstance(row, dict):
        return {"valid": False, "reason": "invalid_record"}

    code = None
    for key in (
        "insCode", "inscode", "instrumentId", "instrumentID",
        "instrument_id", "insID", "insId", "id",
    ):
        value = row.get(key)
        if value is not None:
            if isinstance(value, bool):
                return {"valid": False, "reason": "invalid_stable_instrument_id"}
            code = str(value).strip()
            break

    symbol = None
    for key in (
        "lva", "lVa", "LVA", "lVal18AFC", "symbol", "ticker",
        "Symbol", "shortName", "shortname", "instrumentName",
    ):
        value = row.get(key)
        if value is not None:
            if isinstance(value, bool):
                return {"valid": False, "reason": "invalid_symbol"}
            symbol = str(value).strip()
            break

    if not code:
        return {"valid": False, "reason": "missing_stable_instrument_id"}
    if not symbol:
        return {"valid": False, "reason": "missing_symbol"}

    return {
        "valid": True,
        "instrument_id": code,
        "symbol": symbol,
    }
