"""Read-only profiling of real Stage 08 source data in the central database.

The profiler inspects both observation rows and source-native daily-history
records. It never converts an unverified source calendar or trains from rows
whose market-time semantics have not been explicitly validated.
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


def _source_date_shape(value: Any) -> str:
    """Validate only the stored shape; never infer Gregorian/Jalali semantics."""
    if value is None or not str(value).strip():
        return "missing"
    raw = str(value).strip()
    return "eight_digits_unverified_calendar" if len(raw) == 8 and raw.isdigit() else "invalid_shape"


def _numeric_profile(rows: list[dict[str, Any]], payload_key: str, threshold: float) -> tuple[list[dict], int]:
    field_stats: dict[str, int] = {}
    invalid_json = 0
    for row in rows:
        try:
            payload = json.loads(row.get(payload_key))
        except (TypeError, json.JSONDecodeError):
            invalid_json += 1
            continue
        for path in _flatten_numeric_paths(payload):
            field_stats[path] = field_stats.get(path, 0) + 1
    sample_count = len(rows)
    fields = []
    for path, count in sorted(field_stats.items()):
        coverage = count / sample_count if sample_count else 0.0
        fields.append({
            "path": path,
            "numeric_rows": count,
            "sample_rows": sample_count,
            "coverage": round(coverage, 6),
            "mapping_candidate": coverage >= threshold,
        })
    return fields, invalid_json


class Stage08SourceReadinessProfiler:
    """Inspect central market tables without writes or calendar inference."""

    def __init__(self, database_path: str, *, sample_limit: int = 1000,
                 numeric_coverage_threshold: float = 0.80):
        if sample_limit < 1:
            raise ValueError("sample_limit must be >= 1")
        if not 0 < numeric_coverage_threshold <= 1:
            raise ValueError("numeric_coverage_threshold must be in (0, 1]")
        self.db = Database(database_path)
        self.sample_limit = int(sample_limit)
        self.numeric_coverage_threshold = float(numeric_coverage_threshold)

    def _profile_observations(self, total: int) -> list[dict[str, Any]]:
        grouped = self.db.execute_readonly("""
            SELECT instrument_id, observation_type, source_id, COUNT(*) AS row_count,
                   MIN(COALESCE(observed_at, fetched_at)) AS first_seen,
                   MAX(COALESCE(observed_at, fetched_at)) AS last_seen
            FROM market_observations
            GROUP BY instrument_id, observation_type, source_id
            ORDER BY instrument_id, observation_type, source_id
        """)
        profiles = []
        for group in grouped:
            rows = self.db.execute_readonly("""
                SELECT observation_id, observed_at, fetched_at, payload_json
                FROM market_observations
                WHERE instrument_id=? AND observation_type=? AND source_id=?
                ORDER BY COALESCE(observed_at, fetched_at), observation_id
                LIMIT ?
            """, (group["instrument_id"], group["observation_type"],
                  group["source_id"], self.sample_limit))
            timestamp_counts = {"timezone_aware": 0, "timezone_missing": 0,
                                "missing": 0, "invalid": 0}
            for row in rows:
                timestamp_counts[_timestamp_state(row.get("observed_at") or row.get("fetched_at"))] += 1
            fields, invalid_json = _numeric_profile(rows, "payload_json", self.numeric_coverage_threshold)
            profiles.append({
                "instrument_id": group["instrument_id"],
                "observation_type": group["observation_type"],
                "source_id": group["source_id"],
                "row_count": int(group["row_count"]),
                "sampled_rows": len(rows),
                "first_seen": group["first_seen"],
                "last_seen": group["last_seen"],
                "invalid_json_rows_in_sample": invalid_json,
                "timestamp_quality_in_sample": timestamp_counts,
                "numeric_fields": fields,
                "mapping_candidates": [x["path"] for x in fields if x["mapping_candidate"]],
                "target_mapping": "REQUIRES_EXPLICIT_REVIEW",
            })
        return profiles

    def _profile_daily_history(self) -> dict[str, Any]:
        exists = self.db.execute_readonly(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='market_history_records'")
        if not exists:
            return {"table_available": False, "record_count": 0, "groups": []}

        # Inspect the actual table contract before profiling optional quality fields.
        # All identifiers below come from this fixed allow-list, never from user input.
        table_columns = {
            row["name"] for row in self.db.execute_readonly(
                "PRAGMA table_info(market_history_records)"
            )
        }
        totals = self.db.execute_readonly("""
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN source_date_raw IS NULL OR TRIM(source_date_raw)='' THEN 1 ELSE 0 END) AS missing_date,
                   SUM(CASE WHEN source_date_raw IS NOT NULL AND
                       (LENGTH(TRIM(source_date_raw))<>8 OR TRIM(source_date_raw) GLOB '*[^0-9]*')
                       THEN 1 ELSE 0 END) AS invalid_date_shape
            FROM market_history_records
        """)[0]

        coverage_candidates = (
            "open_price", "high_price", "low_price", "close_price", "volume",
            "value", "trade_count", "price_unit", "volume_unit", "currency",
            "source_calendar", "quality_status", "adjustment_status",
            "raw_json", "normalized_json",
        )
        coverage_fields = [name for name in coverage_candidates if name in table_columns]
        if coverage_fields:
            expressions = ["COUNT(*) AS total"]
            expressions.extend(
                f"SUM(CASE WHEN {name} IS NOT NULL"
                + (f" AND TRIM(CAST({name} AS TEXT))<>''" if name in {
                    "price_unit", "volume_unit", "currency", "source_calendar",
                    "quality_status", "adjustment_status", "raw_json", "normalized_json"
                } else "")
                + f" THEN 1 ELSE 0 END) AS {name}_present"
                for name in coverage_fields
            )
            coverage_row = self.db.execute_readonly(
                "SELECT " + ", ".join(expressions) + " FROM market_history_records"
            )[0]
            total_for_coverage = int(coverage_row["total"] or 0)
            field_coverage = {
                name: {
                    "present_rows": int(coverage_row[f"{name}_present"] or 0),
                    "missing_rows": total_for_coverage - int(coverage_row[f"{name}_present"] or 0),
                    "coverage": round(
                        int(coverage_row[f"{name}_present"] or 0) / total_for_coverage, 6
                    ) if total_for_coverage else 0.0,
                }
                for name in coverage_fields
            }
        else:
            field_coverage = {}

        def value_distribution(column: str) -> list[dict[str, Any]]:
            if column not in table_columns:
                return []
            rows = self.db.execute_readonly(
                f"SELECT {column} AS value, COUNT(*) AS row_count "
                f"FROM market_history_records GROUP BY {column} ORDER BY {column}"
            )
            return [
                {"value": row["value"], "row_count": int(row["row_count"])}
                for row in rows
            ]

        grouped = self.db.execute_readonly("""
            SELECT instrument_id, source_id, source_calendar, COUNT(*) AS row_count,
                   MIN(source_date_raw) AS source_date_min,
                   MAX(source_date_raw) AS source_date_max
            FROM market_history_records
            GROUP BY instrument_id, source_id, source_calendar
            ORDER BY instrument_id, source_id, source_calendar
        """)
        profiles = []
        for group in grouped:
            rows = self.db.execute_readonly("""
                SELECT history_id, source_date_raw, source_calendar, normalized_json
                FROM market_history_records
                WHERE instrument_id=? AND source_id=?
                  AND ((source_calendar IS NULL AND ? IS NULL) OR source_calendar=?)
                ORDER BY source_date_raw, history_id
                LIMIT ?
            """, (group["instrument_id"], group["source_id"], group["source_calendar"],
                  group["source_calendar"], self.sample_limit))
            date_counts = {"eight_digits_unverified_calendar": 0, "missing": 0, "invalid_shape": 0}
            for row in rows:
                date_counts[_source_date_shape(row.get("source_date_raw"))] += 1
            fields, invalid_json = _numeric_profile(rows, "normalized_json", self.numeric_coverage_threshold)
            profiles.append({
                "instrument_id": group["instrument_id"],
                "source_id": group["source_id"],
                "source_calendar": group["source_calendar"],
                "row_count": int(group["row_count"]),
                "sampled_rows": len(rows),
                "source_date_raw_min": group["source_date_min"],
                "source_date_raw_max": group["source_date_max"],
                "source_date_shape_in_sample": date_counts,
                "invalid_normalized_json_rows_in_sample": invalid_json,
                "numeric_fields": fields,
                "mapping_candidates": [x["path"] for x in fields if x["mapping_candidate"]],
                "market_time_mapping": "BLOCKED_UNTIL_SOURCE_CALENDAR_AND_DATE_SEMANTICS_VERIFIED",
                "training_eligible": False,
            })
        return {
            "table_available": True,
            "record_count": int(totals["total"] or 0),
            "missing_source_date_count": int(totals["missing_date"] or 0),
            "invalid_source_date_shape_count": int(totals["invalid_date_shape"] or 0),
            "field_coverage": field_coverage,
            "quality_status_distribution": value_distribution("quality_status"),
            "adjustment_status_distribution": value_distribution("adjustment_status"),
            "coverage_scope": "ALL_ROWS_IN_MARKET_HISTORY_RECORDS",
            "groups": profiles,
            "calendar_inferred": False,
            "training_eligible": False,
            "read_only": True,
            "integrity_check_performed": False,
        }

    def profile(self) -> dict[str, Any]:
        if not self.db.path.is_file():
            return {"status": "DATABASE_MISSING", "database_path": str(self.db.path),
                    "observation_count": 0, "history_record_count": 0,
                    "groups": [], "daily_history": {"table_available": False, "record_count": 0, "groups": []},
                    "writes_performed": False}
        health = self.db.read_only_health_check()
        if not health.get("ok"):
            return {"status": "DATABASE_UNHEALTHY", "database_health": health,
                    "observation_count": None, "history_record_count": None,
                    "groups": [], "writes_performed": False}
        names = {row["name"] for row in self.db.execute_readonly(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        has_observations = "market_observations" in names
        has_daily_history = "market_history_records" in names
        if not has_observations and not has_daily_history:
            return {"status": "MARKET_DATA_TABLES_MISSING",
                    "database_path": str(self.db.path), "observation_count": None,
                    "history_record_count": None, "groups": [],
                    "writes_performed": False, "read_only": True}

        if has_observations:
            total_rows = self.db.execute_readonly("SELECT COUNT(*) AS n FROM market_observations")
            observation_count = int(total_rows[0]["n"])
            profiles = self._profile_observations(observation_count)
        else:
            observation_count = 0
            profiles = []
        daily_history = self._profile_daily_history()
        history_count = int(daily_history.get("record_count", 0))
        status = ("AWAITING_SOURCE" if observation_count == 0 and history_count == 0
                  else "SOURCE_PRESENT_MAPPING_REVIEW_REQUIRED")
        return {
            "status": status,
            "database_path": str(self.db.path),
            "database_health": health,
            "observation_count": observation_count,
            "source_group_count": len(profiles),
            "groups": profiles,
            "daily_history": daily_history,
            "history_record_count": history_count,
            "sample_limit_per_group": self.sample_limit,
            "numeric_coverage_threshold": self.numeric_coverage_threshold,
            "writes_performed": False,
            "training_performed": False,
            "synthetic_data_used": False,
            "target_selection": "NOT_INFERRED",
            "training_eligible": False,
            "read_only": True,
            "integrity_check_performed": False,
        }
