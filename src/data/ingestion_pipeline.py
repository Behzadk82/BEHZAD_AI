"""Raw source capture, explicit staging, quarantine and deterministic replay.

This module is persistence-neutral. Durable writes are delegated to the
existing MarketDataContractService only when an instance is explicitly injected.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from urllib.parse import urlsplit


class IngestionEnvelopeError(ValueError):
    pass


def _utc(value):
    if not isinstance(value, str) or not value.strip():
        raise IngestionEnvelopeError("fetched_at must be a timezone-aware ISO timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise IngestionEnvelopeError("fetched_at is not valid ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise IngestionEnvelopeError("fetched_at timezone is required")
    return parsed.astimezone(timezone.utc).isoformat()


def _canonical(value):
    try:
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise IngestionEnvelopeError("payload must be finite JSON data") from exc


def _endpoint(value):
    if not isinstance(value, str) or not value.strip():
        raise IngestionEnvelopeError("endpoint is required")
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise IngestionEnvelopeError("endpoint must be an absolute HTTP(S) URL")
    if parsed.username or parsed.password:
        raise IngestionEnvelopeError("endpoint credentials are not allowed")
    # Query strings may contain tokens or private request parameters; do not persist them.
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def _redact_params(params):
    if params is None:
        return {}
    if not isinstance(params, dict):
        raise IngestionEnvelopeError("request_params must be a mapping")
    sensitive = ("token", "secret", "password", "authorization", "api_key", "apikey", "credential")

    def redact(value, key=""):
        if any(term in key.casefold() for term in sensitive):
            return "[REDACTED]"
        if isinstance(value, dict):
            return {str(child_key): redact(child, str(child_key)) for child_key, child in value.items()}
        if isinstance(value, list):
            return [redact(child) for child in value]
        return value

    safe = redact(params)
    _canonical(safe)
    return safe


def _capture_integrity_hash(envelope):
    fields = {
        key: envelope.get(key) for key in (
            "schema_version", "source_id", "endpoint", "fetched_at",
            "http_status", "content_type", "request_params",
            "response_bytes", "max_response_bytes", "payload_hash",
            "status", "issues",
        )
    }
    return hashlib.sha256(_canonical(fields).encode("utf-8")).hexdigest()


def _verify_capture_envelope(envelope):
    if not isinstance(envelope, dict):
        raise IngestionEnvelopeError("envelope must be a mapping")
    canonical = _canonical(envelope.get("payload"))
    canonical_size = len(canonical.encode("utf-8"))
    payload_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    if payload_hash != envelope.get("payload_hash"):
        raise IngestionEnvelopeError("captured payload hash mismatch")
    if envelope.get("status") != "captured" or envelope.get("issues") != []:
        raise IngestionEnvelopeError("only a successfully captured source envelope can be staged")
    source_id = envelope.get("source_id")
    if not isinstance(source_id, str) or not source_id.strip():
        raise IngestionEnvelopeError("captured source_id is invalid")
    if envelope.get("endpoint") != _endpoint(envelope.get("endpoint")):
        raise IngestionEnvelopeError("captured endpoint is not sanitized")
    if envelope.get("fetched_at") != _utc(envelope.get("fetched_at")):
        raise IngestionEnvelopeError("captured fetched_at is not normalized")
    status = envelope.get("http_status")
    if isinstance(status, bool) or not isinstance(status, int) or not 200 <= status < 300:
        raise IngestionEnvelopeError("captured HTTP status is not successful")
    media_type = str(envelope.get("content_type") or "").casefold()
    if media_type != "application/json" and not media_type.endswith("+json"):
        raise IngestionEnvelopeError("captured content type is not JSON")
    maximum = envelope.get("max_response_bytes")
    size = envelope.get("response_bytes")
    if (
        isinstance(maximum, bool) or not isinstance(maximum, int)
        or maximum < 1 or maximum > 64 * 1024 * 1024
        or isinstance(size, bool) or not isinstance(size, int)
        or size < canonical_size or size > maximum
    ):
        raise IngestionEnvelopeError("captured response size metadata is invalid")
    params = envelope.get("request_params", {})
    if not isinstance(params, dict) or _redact_params(params) != params:
        raise IngestionEnvelopeError("capture request parameters contain unredacted secrets")
    expected = _capture_integrity_hash(envelope)
    if expected != envelope.get("capture_hash"):
        raise IngestionEnvelopeError("capture envelope integrity hash mismatch")
    return True


def capture_source_response(
    *, source_id, endpoint, fetched_at, payload, http_status=200,
    content_type="application/json", request_params=None,
    response_bytes=None, max_response_bytes=16 * 1024 * 1024,
):
    if not isinstance(source_id, str) or not source_id.strip():
        raise IngestionEnvelopeError("source_id is required")
    if isinstance(http_status, bool) or not isinstance(http_status, int) or not 100 <= http_status <= 599:
        raise IngestionEnvelopeError("http_status must be an integer in 100..599")
    if (
        isinstance(max_response_bytes, bool) or not isinstance(max_response_bytes, int)
        or max_response_bytes < 1 or max_response_bytes > 64 * 1024 * 1024
    ):
        raise IngestionEnvelopeError("max_response_bytes must be an integer in 1..67108864")
    canonical = _canonical(payload)
    canonical_size = len(canonical.encode("utf-8"))
    if response_bytes is None:
        size = canonical_size
    else:
        if isinstance(response_bytes, bool) or not isinstance(response_bytes, int) or response_bytes < 0:
            raise IngestionEnvelopeError("response_bytes must be a non-negative integer")
        size = max(response_bytes, canonical_size)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    issues = []
    if not 200 <= http_status < 300:
        issues.append("http_status_not_success")
    media_type = str(content_type or "").split(";", 1)[0].strip().casefold()
    if media_type != "application/json" and not media_type.endswith("+json"):
        issues.append("content_type_not_json")
    if size > max_response_bytes:
        issues.append("response_exceeds_size_limit")
    envelope = {
        "schema_version": "1.0",
        "source_id": source_id.strip(),
        "endpoint": _endpoint(endpoint),
        "fetched_at": _utc(fetched_at),
        "http_status": http_status,
        "content_type": media_type,
        "request_params": _redact_params(request_params),
        "response_bytes": size,
        "max_response_bytes": max_response_bytes,
        "payload_hash": digest,
        "payload": payload,
        "status": "captured" if not issues else "rejected",
        "issues": issues,
    }
    envelope["capture_hash"] = _capture_integrity_hash(envelope)
    return envelope


def _get_path(value, path):
    current = value
    for part in str(path).split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return None
    return current


def _number(value, name, *, required=False):
    if value is None and not required:
        return None
    if isinstance(value, bool):
        raise ValueError(f"{name}_boolean_not_numeric")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name}_invalid_numeric") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name}_non_finite")
    return result


def _records_at_path(payload, record_path):
    records = _get_path(payload, record_path) if record_path else payload
    if isinstance(records, dict):
        return [records]
    if isinstance(records, list):
        return records
    raise ValueError("record_path_must_resolve_to_object_or_list")


def stage_source_capture(envelope, *, field_mapping, mapping_version, record_path=None):
    """Apply a caller-supplied field map; invalid rows are quarantined, never dropped."""
    _verify_capture_envelope(envelope)
    if not isinstance(field_mapping, dict) or not field_mapping:
        raise IngestionEnvelopeError("explicit field_mapping is required")
    if not isinstance(mapping_version, str) or not mapping_version.strip():
        raise IngestionEnvelopeError("mapping_version is required")
    required = {"instrument_id", "observed_at"}
    allowed_targets = {
        "instrument_id", "observed_at", "interval_code", "open", "high",
        "low", "close", "volume", "value", "price_unit", "volume_unit",
        "adjustment_status", "currency",
    }
    if (
        not required.issubset(field_mapping)
        or any(target not in allowed_targets for target in field_mapping)
        or any(not isinstance(value, str) or not value.strip() for value in field_mapping.values())
    ):
        raise IngestionEnvelopeError("field_mapping must explicitly map instrument_id/observed_at using supported canonical fields")
    raw_records = _records_at_path(envelope["payload"], record_path)
    if not raw_records:
        raise IngestionEnvelopeError("source response contains no records")
    if len(raw_records) > 100000:
        raise IngestionEnvelopeError("source response exceeds the 100000-record staging limit")
    staged, quarantined = [], []
    for index, raw in enumerate(raw_records):
        issues = []
        if not isinstance(raw, dict):
            quarantined.append({
                "record_index": index, "reason_codes": ["record_not_object"],
                "raw_payload": raw,
            })
            continue
        record = {
            "source_id": envelope["source_id"],
            "raw_payload": raw,
            "mapping_version": mapping_version,
            "capture_hash": envelope["payload_hash"],
            "record_index": index,
        }
        for target, path in field_mapping.items():
            value = _get_path(raw, path)
            if value is not None:
                record[target] = value
        try:
            if not isinstance(record.get("instrument_id"), str) or not record["instrument_id"].strip():
                raise ValueError("stable_instrument_id_missing")
            if not isinstance(record.get("observed_at"), str):
                raise ValueError("observed_at_missing_or_invalid")
            observed = _utc(record["observed_at"])
            record["observed_at"] = observed
            for name in ("open", "high", "low", "close", "volume", "value"):
                if name in record:
                    record[name] = _number(record[name], name)
            prices = [record.get(name) for name in ("open", "high", "low", "close")]
            if any(value is not None and value < 0 for value in prices):
                raise ValueError("negative_price")
            for name in ("volume", "value"):
                if record.get(name) is not None and record[name] < 0:
                    raise ValueError(f"negative_{name}")
            high, low = record.get("high"), record.get("low")
            if high is not None and low is not None and high < low:
                raise ValueError("high_below_low")
            for name in ("open", "close"):
                value = record.get(name)
                if value is not None and high is not None and value > high:
                    raise ValueError(f"{name}_above_high")
                if value is not None and low is not None and value < low:
                    raise ValueError(f"{name}_below_low")
            for name in ("price_unit", "volume_unit", "currency"):
                value = record.get(name)
                if value is None or value == "":
                    issues.append(f"{name}_unknown")
                elif not isinstance(value, str):
                    raise ValueError(f"{name}_invalid_type")
            adjustment = record.get("adjustment_status")
            if adjustment is None or adjustment == "":
                issues.append("adjustment_status_unknown")
            elif adjustment not in {"raw", "adjusted", "partially_adjusted", "unknown"}:
                raise ValueError("adjustment_status_invalid")
            record["quality_status"] = "warning" if issues else "valid"
            record["quality_issues"] = sorted(set(issues))
            staged.append(record)
        except (ValueError, IngestionEnvelopeError) as exc:
            quarantined.append({
                "record_index": index,
                "reason_codes": [str(exc)],
                "raw_payload": raw,
            })
    return {
        "status": "staged" if not quarantined else ("partial" if staged else "quarantined"),
        "source_id": envelope["source_id"],
        "capture_hash": envelope["payload_hash"],
        "mapping_version": mapping_version,
        "received_count": len(raw_records),
        "staged_count": len(staged),
        "quarantined_count": len(quarantined),
        "staged_records": staged,
        "quarantine": quarantined,
        "source_payload_preserved": True,
        "missing_metadata_inferred": False,
    }


def replay_source_capture(envelope, *, field_mapping, mapping_version, record_path=None):
    """Verify raw payload hash before deterministic offline restaging."""
    _verify_capture_envelope(envelope)
    return stage_source_capture(
        envelope, field_mapping=field_mapping,
        mapping_version=mapping_version, record_path=record_path,
    )


def persist_staged_batch(staging_result, *, contract_service):
    """Delegate idempotent row writes to the injected central contract gateway.

    Each record is committed by the existing gateway independently. A later
    failure is reported as partial; already-inserted rows are safe to replay
    because the canonical service deduplicates by content hash.
    """
    if not isinstance(staging_result, dict) or staging_result.get("status") not in {"staged", "partial"}:
        raise ValueError("staging result has no persistable records")
    if contract_service is None or not callable(getattr(contract_service, "ingest_record", None)):
        raise TypeError("an existing MarketDataContractService instance is required")
    results = []
    for item in staging_result.get("staged_records", []):
        try:
            results.append(contract_service.ingest_record(item))
        except Exception as exc:
            results.append({
                "status": "error",
                "error_type": type(exc).__name__,
                "record_index": item.get("record_index"),
            })
    quarantined = int(staging_result.get("quarantined_count", 0))
    successful = all(
        item.get("status") in {"inserted", "duplicate"} for item in results
    )
    complete = successful and quarantined == 0
    return {
        "status": "completed" if complete else "partial",
        "attempted": len(results),
        "inserted": sum(item.get("status") == "inserted" for item in results),
        "duplicates": sum(item.get("status") == "duplicate" for item in results),
        "failed": sum(item.get("status") == "error" for item in results),
        "results": results,
        "quarantined_count": quarantined,
        "database_gateway": "injected_existing_market_data_contract_service",
        "transaction_scope": "per_record_idempotent_commits",
    }


__all__ = [
    "IngestionEnvelopeError", "capture_source_response", "stage_source_capture",
    "replay_source_capture", "persist_staged_batch",
]
