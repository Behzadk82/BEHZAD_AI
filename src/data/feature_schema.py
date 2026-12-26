"""Immutable versioned feature schema definitions and compatibility checks."""
from __future__ import annotations

import hashlib
import json


def build_feature_schema(schema_id, version, features, *, availability_basis):
    if not isinstance(schema_id, str) or not schema_id.strip():
        raise ValueError("schema_id is required")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("version is required")
    if not isinstance(availability_basis, str) or not availability_basis.strip():
        raise ValueError("availability_basis is required")
    if not isinstance(features, list) or not features:
        raise ValueError("features must be a non-empty list")
    normalized, names = [], set()
    for index, item in enumerate(features):
        if not isinstance(item, dict):
            raise ValueError(f"features[{index}] must be a mapping")
        name, dtype, unit = item.get("name"), item.get("dtype"), item.get("unit")
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError("feature names must be unique non-empty strings")
        if dtype not in {"float", "integer", "boolean", "string"}:
            raise ValueError(f"unsupported dtype for feature {name}")
        if not isinstance(unit, str) or not unit.strip():
            raise ValueError(f"unit is required for feature {name}")
        names.add(name)
        normalized.append({"name": name, "dtype": dtype, "unit": unit})
    body = {
        "schema_id": schema_id,
        "version": version,
        "availability_basis": availability_basis,
        "features": normalized,
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {**body, "schema_hash": hashlib.sha256(canonical.encode("utf-8")).hexdigest()}


def compare_feature_schemas(previous, candidate):
    if not isinstance(previous, dict) or not isinstance(candidate, dict):
        raise ValueError("both schemas must be mappings")
    if previous.get("schema_id") != candidate.get("schema_id"):
        return {"compatible": False, "change_type": "different_schema_identity", "reasons": ["schema_id_changed"]}
    old_features = previous.get("features", [])
    new_features = candidate.get("features", [])
    if not isinstance(old_features, list) or not isinstance(new_features, list):
        raise ValueError("schema features must be lists")
    try:
        old = {item["name"]: (item["dtype"], item["unit"]) for item in old_features}
        new = {item["name"]: (item["dtype"], item["unit"]) for item in new_features}
    except (KeyError, TypeError) as exc:
        raise ValueError("schema feature definitions are invalid") from exc
    if len(old) != len(old_features) or len(new) != len(new_features):
        raise ValueError("schema feature names must be unique")
    reasons = []
    for name, spec in old.items():
        if name not in new:
            reasons.append(f"feature_removed:{name}")
        elif new[name] != spec:
            reasons.append(f"feature_contract_changed:{name}")
    added = sorted(set(new) - set(old))
    return {
        "compatible": not reasons,
        "change_type": "additive" if not reasons and added else ("unchanged" if not reasons else "breaking"),
        "added_features": added,
        "reasons": reasons,
        "promotion_allowed": not reasons,
    }


__all__ = ["build_feature_schema", "compare_feature_schemas"]
