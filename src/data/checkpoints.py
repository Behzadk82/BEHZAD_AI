"""Versioned in-memory acquisition checkpoints with compare-and-swap semantics."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone


class CheckpointError(ValueError):
    pass


class CheckpointLedger:
    """Process-local checkpoint ledger; not durable until an approved store is added."""

    def __init__(self):
        self._items = {}
        self._events = {}

    @staticmethod
    def _time(value):
        if not isinstance(value, str) or not value.strip():
            raise CheckpointError("cursor_time must be timezone-aware ISO-8601")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise CheckpointError("cursor_time is invalid") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise CheckpointError("cursor_time timezone is required")
        return parsed.astimezone(timezone.utc).isoformat()

    def get(self, source_id, stream_id):
        item = self._items.get((source_id, stream_id))
        return dict(item) if item else None

    def advance(
        self, source_id, stream_id, *, cursor, sequence, cursor_time,
        expected_version, payload_hash, reason="successful_ingestion",
    ):
        if not isinstance(source_id, str) or not source_id.strip():
            raise CheckpointError("source_id is required")
        if not isinstance(stream_id, str) or not stream_id.strip():
            raise CheckpointError("stream_id is required")
        if not isinstance(cursor, (str, int, float)) or isinstance(cursor, bool):
            raise CheckpointError("cursor must be a string or finite numeric scalar")
        if isinstance(cursor, str) and not cursor.strip():
            raise CheckpointError("cursor string must not be empty")
        if isinstance(cursor, float) and not math.isfinite(cursor):
            raise CheckpointError("cursor must be finite numeric scalar")
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
            raise CheckpointError("sequence must be a non-negative integer")
        if isinstance(expected_version, bool) or not isinstance(expected_version, int) or expected_version < 0:
            raise CheckpointError("expected_version must be a non-negative integer")
        if not isinstance(payload_hash, str) or len(payload_hash) != 64 or any(
            char not in "0123456789abcdefABCDEF" for char in payload_hash
        ):
            raise CheckpointError("payload_hash must be a SHA-256 digest")
        if not isinstance(reason, str) or not reason.strip():
            raise CheckpointError("checkpoint reason is required")
        normalized_time = self._time(cursor_time)
        normalized_payload_hash = payload_hash.lower()
        key = (source_id, stream_id)
        current = self._items.get(key)
        current_version = current["version"] if current else 0
        if expected_version != current_version:
            raise CheckpointError("checkpoint_version_conflict")
        if current:
            if sequence < current["sequence"]:
                raise CheckpointError("checkpoint_rewind_rejected")
            if sequence == current["sequence"]:
                if cursor == current["cursor"] and normalized_time == current["cursor_time"] and normalized_payload_hash == current["payload_hash"]:
                    return {**current, "status": "unchanged"}
                raise CheckpointError("same_sequence_checkpoint_conflict")
            if datetime.fromisoformat(normalized_time) < datetime.fromisoformat(current["cursor_time"]):
                raise CheckpointError("checkpoint_time_regression_rejected")
        now = datetime.now(timezone.utc).isoformat()
        record = {
            "source_id": source_id,
            "stream_id": stream_id,
            "cursor": cursor,
            "sequence": sequence,
            "cursor_time": normalized_time,
            "payload_hash": normalized_payload_hash,
            "version": current_version + 1,
            "updated_at": now,
            "reason": reason,
            "durability": "process_local_not_persisted",
        }
        canonical = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
        record["checkpoint_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        self._items[key] = record
        self._events.setdefault(key, []).append(dict(record))
        return {**record, "status": "advanced"}

    def history(self, source_id, stream_id):
        return [dict(item) for item in self._events.get((source_id, stream_id), [])]


__all__ = ["CheckpointError", "CheckpointLedger"]
