import json
import sqlite3
from datetime import datetime, timezone

from src.ai_ecosystem.source_readiness import Stage08SourceReadinessProfiler


def _database(path, rows):
    conn = sqlite3.connect(path)
    conn.executescript("""
      CREATE TABLE schema_migrations(version TEXT PRIMARY KEY, checksum TEXT NOT NULL, applied_at TEXT NOT NULL);
      CREATE TABLE market_observations(
        observation_id TEXT PRIMARY KEY, instrument_id TEXT NOT NULL,
        observation_type TEXT NOT NULL, observed_at TEXT, fetched_at TEXT NOT NULL,
        source_id TEXT NOT NULL, payload_json TEXT NOT NULL, payload_hash TEXT NOT NULL
      );
    """)
    for i, payload in enumerate(rows):
        stamp = datetime(2026, 1, 1, tzinfo=timezone.utc).isoformat()
        conn.execute("INSERT INTO market_observations VALUES(?,?,?,?,?,?,?,?)",
            (f"o{i}", "INS-1", "daily_bar", stamp, stamp, "SRC-1",
             json.dumps(payload), f"h{i}"))
    conn.commit(); conn.close()


def test_empty_database_reports_awaiting_source_without_writes(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [])
    before = path.read_bytes()
    out = Stage08SourceReadinessProfiler(str(path)).profile()
    assert out["status"] == "AWAITING_SOURCE"
    assert out["observation_count"] == 0
    assert out["writes_performed"] is False
    assert path.read_bytes() == before


def test_profiles_nested_numeric_fields_and_never_infers_target(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [{"ohlcv": {"close": 10 + i, "volume": 100 + i},
                      "label": "not numeric"} for i in range(10)])
    out = Stage08SourceReadinessProfiler(str(path)).profile()
    group = out["groups"][0]
    candidates = {x["path"] for x in group["numeric_fields"] if x["mapping_candidate"]}
    assert out["status"] == "SOURCE_PRESENT_MAPPING_REVIEW_REQUIRED"
    assert candidates == {"ohlcv.close", "ohlcv.volume"}
    assert out["target_selection"] == "NOT_INFERRED"
    assert group["target_mapping"] == "REQUIRES_EXPLICIT_REVIEW"
    assert out["synthetic_data_used"] is False


def test_invalid_json_and_timezone_quality_are_reported(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [{"close": 1}])
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO market_observations VALUES(?,?,?,?,?,?,?,?)",
        ("bad", "INS-1", "daily_bar", "2026-01-02T00:00:00", "2026-01-02T00:00:01",
         "SRC-1", "{bad json", "bad-hash"))
    conn.commit(); conn.close()
    out = Stage08SourceReadinessProfiler(str(path)).profile()
    group = out["groups"][0]
    assert group["invalid_json_rows_in_sample"] == 1
    assert group["timestamp_quality_in_sample"]["timezone_missing"] == 1
