"""Read-only profiling of real Stage 08 source observations.

This module never inserts, updates, deletes, imputes, or trains. It reports
field-path coverage to support an explicitly reviewed feature/target mapping.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from src.core.database import Database


def _flatten_numeric_paths(value: Any, prefix: str = "") -> dict[str, float]:
    found: dict[str, float] = {}
    if not isinstance(value, dict):
        return found
    for raw_key, child in value.items():
        key = str(raw_key).strip()
        if not key:
            continue
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(child, dict):
            found.update(_flatten_numeric_paths(child, path))
        elif isinstance(child, (int, float)) and not isinstance(child, bool):
            # JSON numeric values are finite by specification, but guard anyway.
            number = float(child)
            if number == number and abs(number) != float("inf"):
                found[path] = number
    return found


def _timestamp_state(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        return "missing"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return "invalid"
    return "timezone_aware" if parsed.tzinfo is not None else "timezone_missing"


class Stage08SourceReadinessProfiler:
    """Inspect the existing central market_observations table without writes."""

    def __init__(self, database_path: str, *, sample_limit: int = 1000,
                 numeric_coverage_threshold: float = 0.80):
        if sample_limit < 1:
            raise ValueError("sample_limit must be >= 1")
        if not 0 < numeric_coverage_threshold <= 1:
            raise ValueError("numeric_coverage_threshold must be in (0, 1]")
        self.db = Database(database_path)
        self.sample_limit = int(sample_limit)
        self.numeric_coverage_threshold = float(numeric_coverage_threshold)

    def profile(self) -> dict[str, Any]:
        if not self.db.path.is_file():
            return {"status": "DATABASE_MISSING", "database_path": str(self.db.path),
                    "observation_count": 0, "groups": [], "writes_performed": False}
        health = self.db.health_check()
        if not health.get("ok"):
            return {"status": "DATABASE_UNHEALTHY", "database_health": health,
                    "observation_count": None, "groups": [], "writes_performed": False}
        table_rows = self.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='market_observations'")
        if not table_rows:
            return {"status": "MARKET_OBSERVATIONS_TABLE_MISSING",
                    "database_path": str(self.db.path), "observation_count": None,
                    "groups": [], "writes_performed": False}

        total_rows = self.db.execute("SELECT COUNT(*) AS n FROM market_observations")
        total = int(total_rows[0]["n"])
        grouped = self.db.execute("""
            SELECT instrument_id, observation_type, source_id, COUNT(*) AS row_count,
                   MIN(COALESCE(observed_at, fetched_at)) AS first_seen,
                   MAX(COALESCE(observed_at, fetched_at)) AS last_seen
            FROM market_observations
            GROUP BY instrument_id, observation_type, source_id
            ORDER BY instrument_id, observation_type, source_id
        """)
        profiles = []
        for group in grouped:
            rows = self.db.execute("""
                SELECT observation_id, observed_at, fetched_at, payload_json
                FROM market_observations
                WHERE instrument_id=? AND observation_type=? AND source_id=?
                ORDER BY COALESCE(observed_at, fetched_at), observation_id
                LIMIT ?
            """, (group["instrument_id"], group["observation_type"],
                  group["source_id"], self.sample_limit))
            field_stats: dict[str, dict[str, int]] = {}
            invalid_json = 0
            timestamp_counts = {"timezone_aware": 0, "timezone_missing": 0,
                                "missing": 0, "invalid": 0}
            for row in rows:
                ts = row.get("observed_at") or row.get("fetched_at")
                timestamp_counts[_timestamp_state(ts)] += 1
                try:
                    payload = json.loads(row["payload_json"])
                except (TypeError, json.JSONDecodeError):
                    invalid_json += 1
                    continue
                for path, _number in _flatten_numeric_paths(payload).items():
                    stat = field_stats.setdefault(path, {"numeric_rows": 0})
                    stat["numeric_rows"] += 1
            sample_count = len(rows)
            numeric_fields = []
            for path, stat in sorted(field_stats.items()):
                count = stat["numeric_rows"]
                coverage = count / sample_count if sample_count else 0.0
                numeric_fields.append({"path": path, "numeric_rows": count,
                                       "sample_rows": sample_count,
                                       "coverage": round(coverage, 6),
                                       "mapping_candidate": coverage >= self.numeric_coverage_threshold})
            profiles.append({
                "instrument_id": group["instrument_id"],
                "observation_type": group["observation_type"],
                "source_id": group["source_id"],
                "row_count": int(group["row_count"]),
                "sampled_rows": sample_count,
                "first_seen": group["first_seen"], "last_seen": group["last_seen"],
                "invalid_json_rows_in_sample": invalid_json,
                "timestamp_quality_in_sample": timestamp_counts,
                "numeric_fields": numeric_fields,
                "mapping_candidates": [x["path"] for x in numeric_fields if x["mapping_candidate"]],
                "target_mapping": "REQUIRES_EXPLICIT_REVIEW",
            })
        return {
            "status": "AWAITING_SOURCE" if total == 0 else "SOURCE_PRESENT_MAPPING_REVIEW_REQUIRED",
            "database_path": str(self.db.path), "database_health": health,
            "observation_count": total, "source_group_count": len(profiles),
            "sample_limit_per_group": self.sample_limit,
            "numeric_coverage_threshold": self.numeric_coverage_threshold,
            "groups": profiles,
            "writes_performed": False,
            "training_performed": False,
            "synthetic_data_used": False,
            "target_selection": "NOT_INFERRED",
        }
