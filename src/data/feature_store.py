"""Process-local versioned feature store; persistence deliberately disabled."""
from __future__ import annotations

import math
import hashlib
import json
from datetime import datetime
from .feature_schema import compare_feature_schemas


class InMemoryFeatureStore:
    def __init__(self):
        self._schemas = {}
        self._snapshots = {}

    def register_schema(self, schema):
        if not isinstance(schema, dict) or not schema.get("schema_hash"):
            raise ValueError("a hashed feature schema is required")
        body = {
            "schema_id": schema.get("schema_id"),
            "version": schema.get("version"),
            "availability_basis": schema.get("availability_basis"),
            "features": schema.get("features"),
        }
        try:
            calculated_schema_hash = hashlib.sha256(json.dumps(
                body, sort_keys=True, separators=(",", ":"), allow_nan=False,
            ).encode("utf-8")).hexdigest()
        except (TypeError, ValueError) as exc:
            raise ValueError("feature schema is not finite canonical JSON") from exc
        if calculated_schema_hash != schema["schema_hash"]:
            raise ValueError("feature schema hash does not match schema content")
        key = (schema["schema_id"], schema["version"])
        if key in self._schemas:
            if self._schemas[key]["schema_hash"] != schema["schema_hash"]:
                raise ValueError("immutable feature schema version conflict")
            return {"status": "unchanged", "schema_hash": schema["schema_hash"]}
        versions = [item for item in self._schemas.values() if item["schema_id"] == schema["schema_id"]]
        for previous in versions:
            compatibility = compare_feature_schemas(previous, schema)
            if not compatibility["compatible"]:
                raise ValueError("breaking feature schema change: " + ", ".join(compatibility["reasons"]))
        self._schemas[key] = dict(schema)
        return {"status": "registered", "schema_hash": schema["schema_hash"]}

    def write_snapshot(self, snapshot, *, schema_id, version):
        schema = self._schemas.get((schema_id, version))
        if not schema:
            raise KeyError("feature schema version is not registered")
        if not isinstance(snapshot, dict) or snapshot.get("status") != "READY":
            raise ValueError("only READY point-in-time snapshots can be stored")
        if snapshot.get("future_records_used") is not False:
            raise ValueError("future records are not allowed")
        as_of = snapshot.get("as_of")
        if not isinstance(as_of, str):
            raise ValueError("snapshot as_of timestamp is required")
        try:
            cutoff = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("snapshot as_of timestamp is invalid") from exc
        if cutoff.tzinfo is None or cutoff.utcoffset() is None:
            raise ValueError("snapshot as_of timezone is required")
        features = {item["name"]: item for item in schema["features"]}
        records = snapshot.get("records")
        if not isinstance(records, list) or not records:
            raise ValueError("snapshot records must be a non-empty list")
        for record in records:
            if not isinstance(record, dict) or record.get("feature_name") not in features:
                raise ValueError("snapshot contains a feature outside the registered schema")
            if not isinstance(record.get("instrument_id"), str) or not record["instrument_id"].strip():
                raise ValueError("snapshot instrument identity is required")
            available_at = record.get("available_at")
            if not isinstance(available_at, str):
                raise ValueError("snapshot record availability time is required")
            available = datetime.fromisoformat(available_at.replace("Z", "+00:00"))
            if available.tzinfo is None or available.utcoffset() is None or available > cutoff:
                raise ValueError("snapshot contains a record unavailable as of the cutoff")
            feature = features[record["feature_name"]]
            if record.get("unit") != feature["unit"]:
                raise ValueError("snapshot feature unit does not match registered schema")
            value = record.get("value")
            if feature["dtype"] in {"float", "integer"}:
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                    raise ValueError("snapshot numeric feature value is invalid")
                if feature["dtype"] == "integer" and int(value) != value:
                    raise ValueError("snapshot integer feature value is not integral")
        digest = snapshot.get("snapshot_hash")
        if not isinstance(digest, str) or len(digest) != 64 or any(
            char not in "0123456789abcdefABCDEF" for char in digest
        ):
            raise ValueError("snapshot_hash must be a SHA-256 digest")
        hash_body = {
            "as_of": snapshot.get("as_of"),
            "identity_fields": snapshot.get("identity_fields"),
            "records": records,
            "excluded_count": snapshot.get("excluded_count"),
            "quarantined_count": snapshot.get("quarantined_count"),
            "conflict_count": snapshot.get("conflict_count"),
        }
        calculated = hashlib.sha256(json.dumps(
            hash_body, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")).hexdigest()
        if calculated != digest:
            raise ValueError("snapshot hash does not match snapshot content")
        if snapshot.get("quarantined_count") or snapshot.get("conflict_count"):
            raise ValueError("snapshot contains quarantined or conflicting records")
        key = (digest, schema_id, version)
        if key in self._snapshots:
            return {"status": "duplicate", "snapshot_hash": snapshot["snapshot_hash"]}
        item = {
            "snapshot": dict(snapshot),
            "schema_hash": schema["schema_hash"],
            "schema_id": schema_id,
            "schema_version": version,
            "durability": "process_local_not_persisted",
        }
        self._snapshots[key] = item
        return {"status": "stored_in_memory", "snapshot_hash": snapshot["snapshot_hash"]}

    def latest_as_of(self, *, instrument_id, as_of, schema_id, version):
        if not isinstance(as_of, str):
            raise ValueError("as_of must be a timezone-aware ISO timestamp")
        cutoff = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
        if cutoff.tzinfo is None or cutoff.utcoffset() is None:
            raise ValueError("as_of timezone is required")
        candidates = []
        for item in self._snapshots.values():
            snapshot = item["snapshot"]
            if item["schema_id"] != schema_id or item["schema_version"] != version:
                continue
            if any(record.get("instrument_id") == instrument_id for record in snapshot.get("records", [])):
                stamp = datetime.fromisoformat(snapshot["as_of"].replace("Z", "+00:00"))
                if stamp <= cutoff:
                    candidates.append((stamp, item))
        if not candidates:
            return None
        return {
            "snapshot": dict(max(candidates, key=lambda pair: pair[0])[1]["snapshot"]),
            "schema_hash": max(candidates, key=lambda pair: pair[0])[1]["schema_hash"],
            "schema_id": schema_id,
            "schema_version": version,
            "durability": "process_local_not_persisted",
        }


__all__ = ["InMemoryFeatureStore"]
