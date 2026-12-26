"""Explicit acceptance gate and reproducible manifest for research datasets."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from typing import Any

from .modeling import dataset_fingerprint


class DatasetAcceptanceError(ValueError):
    pass


def _aware(value: Any, name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise DatasetAcceptanceError(f"{name} must be a non-empty ISO timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise DatasetAcceptanceError(f"{name} must be an ISO timestamp") from exc
    if parsed.tzinfo is None:
        raise DatasetAcceptanceError(f"{name} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _finite_matrix(values, name):
    if isinstance(values, (str, bytes)) or not hasattr(values, "__iter__"):
        raise DatasetAcceptanceError(f"{name} must be a matrix")
    result = []
    width = None
    for row_index, row in enumerate(values):
        if isinstance(row, (str, bytes)) or not hasattr(row, "__iter__"):
            raise DatasetAcceptanceError(f"{name}[{row_index}] must be a row")
        current = []
        for column, value in enumerate(row):
            if isinstance(value, bool):
                raise DatasetAcceptanceError(f"{name}[{row_index}][{column}] must not be boolean")
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise DatasetAcceptanceError(f"{name}[{row_index}][{column}] must be numeric") from exc
            if not math.isfinite(number):
                raise DatasetAcceptanceError(f"{name}[{row_index}][{column}] must be finite")
            current.append(number)
        if width is None:
            width = len(current)
        if not current or len(current) != width:
            raise DatasetAcceptanceError(f"{name} rows must have one consistent non-empty width")
        result.append(current)
    if not result:
        raise DatasetAcceptanceError(f"{name} must not be empty")
    if len(result) > 100000 or (width or 0) > 1000:
        raise DatasetAcceptanceError(f"{name} exceeds the 100000-row or 1000-column safety limit")
    return result


def assess_research_dataset(
    dataset: dict[str, Any],
    *,
    source_authorized: bool = False,
    calendar_verified: bool = False,
    price_basis_verified: bool = False,
) -> dict[str, Any]:
    """Fail closed unless identity, source, time, target and numeric evidence exist."""
    if not isinstance(dataset, dict):
        raise DatasetAcceptanceError("dataset must be a mapping")
    if any(not isinstance(flag, bool) for flag in (
        source_authorized, calendar_verified, price_basis_verified
    )):
        raise DatasetAcceptanceError("acceptance flags must be explicit booleans")

    reasons = []
    instrument_id = dataset.get("instrument_id")
    source_ids = dataset.get("source_ids")
    feature_names = dataset.get("feature_names")
    if not isinstance(instrument_id, str) or not instrument_id.strip():
        reasons.append("stable_instrument_identity_missing")
    if not isinstance(source_ids, list) or not source_ids or len(source_ids) > 100 or any(
        not isinstance(item, str) or not item.strip() for item in source_ids
    ) or len(set(source_ids)) != len(source_ids):
        reasons.append("source_lineage_missing_or_invalid")
    if not isinstance(dataset.get("source_authorization_reference"), str) or not dataset["source_authorization_reference"].strip():
        reasons.append("source_authorization_reference_missing")
    if not source_authorized:
        reasons.append("source_authorization_not_verified")
    if not isinstance(dataset.get("source_calendar"), str) or not dataset["source_calendar"].strip():
        reasons.append("source_calendar_identity_missing")
    if not calendar_verified:
        reasons.append("source_calendar_not_verified")
    if not price_basis_verified:
        reasons.append("price_basis_not_verified")
    if not isinstance(feature_names, list) or not feature_names or len(feature_names) > 1000 or any(
        not isinstance(name, str) or not name.strip() for name in feature_names
    ) or len(set(feature_names)) != len(feature_names):
        reasons.append("feature_schema_missing_or_invalid")
    if not isinstance(dataset.get("target_definition"), str) or not dataset["target_definition"].strip():
        reasons.append("target_definition_missing")
    horizon = dataset.get("target_horizon_bars")
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1:
        reasons.append("target_horizon_missing_or_invalid")
    if not isinstance(dataset.get("price_basis"), str) or not dataset["price_basis"].strip():
        reasons.append("price_basis_missing")

    try:
        X = _finite_matrix(dataset.get("X"), "X")
        y = dataset.get("y")
        if isinstance(y, (str, bytes)) or not hasattr(y, "__iter__"):
            raise DatasetAcceptanceError("y must be a numeric sequence")
        target = []
        for index, value in enumerate(y):
            if isinstance(value, bool):
                raise DatasetAcceptanceError(f"y[{index}] must not be boolean")
            number = float(value)
            if not math.isfinite(number):
                raise DatasetAcceptanceError(f"y[{index}] must be finite")
            target.append(number)
        if len(X) != len(target):
            raise DatasetAcceptanceError("X/y sample count mismatch")
        if isinstance(feature_names, list) and X and len(feature_names) != len(X[0]):
            raise DatasetAcceptanceError("feature_names width does not match X")
    except (DatasetAcceptanceError, TypeError, ValueError, OverflowError) as exc:
        reasons.append(f"numeric_dataset_invalid:{exc}")
        X, target = [], []

    feature_times = dataset.get("feature_times")
    target_times = dataset.get("target_times")
    if not isinstance(feature_times, list) or not isinstance(target_times, list) or (
        len(feature_times) != len(target_times) or len(feature_times) != len(X)
    ):
        reasons.append("feature_target_timestamp_alignment_invalid")
    else:
        try:
            feature_instants = [_aware(value, f"feature_times[{i}]") for i, value in enumerate(feature_times)]
            target_instants = [_aware(value, f"target_times[{i}]") for i, value in enumerate(target_times)]
            if any(feature_instants[i] >= feature_instants[i + 1] for i in range(len(feature_instants) - 1)):
                reasons.append("feature_timestamps_not_strictly_increasing")
            if any(target_instants[i] <= feature_instants[i] for i in range(len(feature_instants))):
                reasons.append("target_time_not_after_feature_time")
            if any(target_instants[i] >= target_instants[i + 1] for i in range(len(target_instants) - 1)):
                reasons.append("target_timestamps_not_strictly_increasing")
        except DatasetAcceptanceError as exc:
            reasons.append(f"timestamp_validation_failed:{exc}")

    alignment = dataset.get("target_alignment")
    if not isinstance(alignment, list) or len(alignment) != len(X):
        reasons.append("target_alignment_evidence_missing_or_invalid")
    elif isinstance(horizon, int) and not isinstance(horizon, bool):
        for index, item in enumerate(alignment):
            if not isinstance(item, dict):
                reasons.append(f"target_alignment_row_{index}_invalid")
                break
            source_index = item.get("source_row_index")
            target_index = item.get("target_row_index")
            if (
                isinstance(source_index, bool) or not isinstance(source_index, int)
                or isinstance(target_index, bool) or not isinstance(target_index, int)
                or source_index < 0 or target_index <= source_index
                or target_index - source_index != horizon
            ):
                reasons.append(f"target_alignment_row_{index}_horizon_mismatch")
                break

    supplied_hash = dataset.get("dataset_hash")
    calculated_hash = None
    if X and target:
        calculated_hash = dataset_fingerprint(X, target)
        if supplied_hash != calculated_hash:
            reasons.append("dataset_hash_mismatch")
    if not source_authorized or not calendar_verified or not price_basis_verified:
        status = "BLOCKED"
    else:
        status = "ACCEPTED" if not reasons else "BLOCKED"
    return {
        "status": status,
        "promotion_or_training_allowed": status == "ACCEPTED",
        "sample_count": len(X),
        "feature_count": len(feature_names) if isinstance(feature_names, list) else 0,
        "instrument_id": instrument_id,
        "source_ids": source_ids if isinstance(source_ids, list) else [],
        "dataset_hash": calculated_hash,
        "reasons": reasons,
        "evidence": {
            "source_authorized": source_authorized,
            "calendar_verified": calendar_verified,
            "price_basis_verified": price_basis_verified,
            "timestamps_timezone_aware": not any("timestamp" in item for item in reasons),
            "numeric_values_finite": not any("numeric_dataset_invalid" in item for item in reasons),
        },
        "scope": "research_dataset_acceptance_only_no_real_order_execution",
    }


def build_dataset_manifest(dataset: dict[str, Any], acceptance: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(dataset, dict) or not isinstance(acceptance, dict):
        raise DatasetAcceptanceError("dataset and acceptance must be mappings")
    feature_times = dataset.get("feature_times") or []
    target_times = dataset.get("target_times") or []
    raw_source_ids = dataset.get("source_ids") or []
    safe_source_ids = (
        sorted(raw_source_ids)
        if isinstance(raw_source_ids, list) and all(isinstance(item, str) for item in raw_source_ids)
        else []
    )
    try:
        alignment_json = json.dumps(
            dataset.get("target_alignment") or [], sort_keys=True,
            separators=(",", ":"), allow_nan=False
        )
        alignment_hash = hashlib.sha256(alignment_json.encode("utf-8")).hexdigest()
    except (TypeError, ValueError):
        alignment_hash = None
    manifest = {
        "schema_version": "1.0",
        "dataset_hash": acceptance.get("dataset_hash"),
        "acceptance_status": acceptance.get("status"),
        "instrument_id": dataset.get("instrument_id"),
        "source_ids": safe_source_ids,
        "source_authorization_reference": dataset.get("source_authorization_reference"),
        "source_calendar": dataset.get("source_calendar"),
        "feature_names": dataset.get("feature_names"),
        "target_definition": dataset.get("target_definition"),
        "target_horizon_bars": dataset.get("target_horizon_bars"),
        "price_basis": dataset.get("price_basis"),
        "feature_time_start": feature_times[0] if feature_times else None,
        "feature_time_end": feature_times[-1] if feature_times else None,
        "target_time_start": target_times[0] if target_times else None,
        "target_time_end": target_times[-1] if target_times else None,
        "target_alignment_sha256": alignment_hash,
        "sample_count": acceptance.get("sample_count"),
        "evidence": acceptance.get("evidence"),
        "rejection_reasons": acceptance.get("reasons"),
    }
    canonical = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    manifest["manifest_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return manifest


__all__ = ["DatasetAcceptanceError", "assess_research_dataset", "build_dataset_manifest"]
