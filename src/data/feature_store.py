"""Process-local versioned feature store; persistence deliberately disabled."""
from __future__ import annotations

from .feature_schema import compare_feature_schemas


class InMemoryFeatureStore:
    def __init__(self):
        self._schemas = {}
        self._snapshots = {}

    def register_schema(self, schema):
        if not isinstance(schema, dict) or not schema.get("schema_hash"):
            raise ValueError("a hashed feature schema is required")
        key = (schema["schema_id"], schema["version"])
        if key in self._schemas:
            if self._schemas[key]["schema_hash"] != schema["schema_hash"]:
                raise ValueError("immutable feature schema version conflict")
            return {"status": "unchanged", "schema_hash": schema["schema_hash"]}
        versions = [item for item in self._schemas.values() if item["schema_id"] == schema["schema_id"]]
        if versions:
            latest = sorted(versions, key=lambda item: item["version"])[-1]
            compatibility = compare_feature_schemas(latest, schema)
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
        key = (snapshot["snapshot_hash"], schema_id, version)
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
        from datetime import datetime
        cutoff = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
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
        return max(candidates, key=lambda pair: pair[0])[1]


__all__ = ["InMemoryFeatureStore"]
