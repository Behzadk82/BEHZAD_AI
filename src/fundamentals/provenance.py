"""Strict, deterministic lineage envelopes for fundamental metrics."""
from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping


class ProvenanceError(ValueError):
    pass


def _validate_json(value, path="payload"):
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ProvenanceError(f"{path} contains a non-finite number")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate_json(item, f"{path}[{index}]")
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ProvenanceError(f"{path} keys must be strings")
            _validate_json(item, f"{path}.{key}")
        return
    raise ProvenanceError(f"{path} contains unsupported value type")


def _ids(values, field):
    if values is None:
        return []
    if isinstance(values, (str, bytes)):
        raise ProvenanceError(f"{field} must be a sequence of non-empty IDs")
    try:
        items = list(values)
    except TypeError as exc:
        raise ProvenanceError(f"{field} must be a sequence of non-empty IDs") from exc
    if any(not isinstance(item, str) or not item.strip() for item in items):
        raise ProvenanceError(f"{field} must contain non-empty string IDs")
    normalized = [item.strip() for item in items]
    if len(set(normalized)) != len(normalized):
        raise ProvenanceError(f"{field} must not contain duplicate IDs")
    return sorted(normalized)


def metric_provenance(
    *,
    metric_id,
    value,
    formula,
    inputs,
    source_document_ids=None,
    source_row_ids=None,
    formula_version="1.0",
):
    if any(not isinstance(item, str) or not item.strip()
           for item in (metric_id, formula, formula_version)):
        raise ProvenanceError("metric_id, formula and formula_version are required")
    if not isinstance(inputs, Mapping) or not inputs:
        raise ProvenanceError("inputs must be a non-empty mapping")
    docs = _ids(source_document_ids, "source_document_ids")
    rows = _ids(source_row_ids, "source_row_ids")
    status = "traceable" if docs and rows else "unverified_source_lineage"
    payload = {
        "metric_id": metric_id.strip(),
        "value": value,
        "formula": formula.strip(),
        "formula_version": formula_version.strip(),
        "inputs": dict(inputs),
        "source_document_ids": docs,
        "source_row_ids": rows,
        "lineage_status": status,
    }
    _validate_json(payload)
    try:
        raw = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ProvenanceError("provenance payload must be finite JSON") from exc
    payload["lineage_hash"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return payload
