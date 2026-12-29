import pytest
import json
import sqlite3
from datetime import datetime, timezone

from src.ai_ecosystem.source_readiness import Stage08SourceReadinessProfiler
from src.core.database import Database


def _database(path, rows):
    conn = sqlite3.connect(path)
    conn.executescript("""
      CREATE TABLE schema_migrations(version TEXT PRIMARY KEY, checksum TEXT NOT NULL, applied_at TEXT NOT NULL);
      CREATE TABLE market_observations(
        observation_id TEXT PRIMARY KEY, instrument_id TEXT NOT NULL,
        observation_type TEXT NOT NULL, observed_at TEXT, fetched_at TEXT NOT NULL,
        source_id TEXT NOT NULL, payload_json TEXT NOT NULL, payload_hash TEXT NOT NULL
      );
      CREATE TABLE market_history_records(
        history_id INTEGER PRIMARY KEY, instrument_id TEXT NOT NULL, symbol TEXT NOT NULL,
        source_id TEXT NOT NULL, source_record_id TEXT, source_date_raw TEXT,
        source_calendar TEXT, open_price REAL, high_price REAL, low_price REAL,
        close_price REAL, previous_close REAL, volume REAL, value REAL,
        trade_count REAL, price_unit TEXT, volume_unit TEXT, currency TEXT,
        adjustment_status TEXT NOT NULL, raw_json TEXT NOT NULL,
        normalized_json TEXT NOT NULL, content_hash TEXT NOT NULL,
        quality_status TEXT NOT NULL, batch_id INTEGER NOT NULL, fetched_at TEXT NOT NULL
      );
    """)
    for i, payload in enumerate(rows):
        stamp = datetime(2026, 1, 1, tzinfo=timezone.utc).isoformat()
        conn.execute("INSERT INTO market_observations VALUES(?,?,?,?,?,?,?,?)",
            (f"o{i}", "INS-1", "daily_bar", stamp, stamp, "SRC-1",
             json.dumps(payload), f"h{i}"))
    conn.commit()
    conn.close()


def test_empty_database_reports_awaiting_source_without_writes(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [])
    before = path.read_bytes()
    out = Stage08SourceReadinessProfiler(str(path)).profile()
    assert out["status"] == "AWAITING_SOURCE"
    assert out["observation_count"] == 0
    assert out["history_record_count"] == 0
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
    assert out["training_eligible"] is False


def test_invalid_json_and_timezone_quality_are_reported(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [{"close": 1}])
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO market_observations VALUES(?,?,?,?,?,?,?,?)",
        ("bad", "INS-1", "daily_bar", "2026-01-02T00:00:00", "2026-01-02T00:00:01",
         "SRC-1", "{bad json", "bad-hash"))
    conn.commit()
    conn.close()
    out = Stage08SourceReadinessProfiler(str(path)).profile()
    group = out["groups"][0]
    assert group["invalid_json_rows_in_sample"] == 1
    assert group["timestamp_quality_in_sample"]["timezone_missing"] == 1


def test_daily_history_is_profiled_without_calendar_or_training_inference(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [])
    conn = sqlite3.connect(path)
    for i in range(12):
        conn.execute("""
            INSERT INTO market_history_records(
              history_id,instrument_id,symbol,source_id,source_date_raw,source_calendar,
              open_price,high_price,low_price,close_price,volume,adjustment_status,
              raw_json,normalized_json,content_hash,quality_status,batch_id,fetched_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (i + 1, "INS-1", "نماد", "TSETMC", f"140201{i+1:02d}", None,
              100+i, 110+i, 95+i, 105+i, 1000+i, "unknown", "{}",
              json.dumps({"open_price": 100+i, "high_price": 110+i,
                          "low_price": 95+i, "close_price": 105+i, "volume": 1000+i}),
              f"hash-{i}", "unverified", 1, "2026-12-16T10:00:00+00:00"))
    conn.commit()
    conn.close()

    out = Stage08SourceReadinessProfiler(str(path)).profile()
    assert out["status"] == "SOURCE_PRESENT_MAPPING_REVIEW_REQUIRED"
    assert out["observation_count"] == 0
    assert out["history_record_count"] == 12
    history = out["daily_history"]
    assert history["calendar_inferred"] is False
    assert history["training_eligible"] is False
    group = history["groups"][0]
    assert group["source_date_shape_in_sample"]["eight_digits_unverified_calendar"] == 12
    assert group["market_time_mapping"] == "BLOCKED_UNTIL_SOURCE_CALENDAR_AND_DATE_SEMANTICS_VERIFIED"
    assert set(group["mapping_candidates"]) == {"close_price", "high_price", "low_price", "open_price", "volume"}
    assert {x["path"] for x in group["numeric_fields"]} == {
        "close_price", "high_price", "low_price", "open_price", "volume"
    }


def test_configured_numeric_coverage_threshold_is_respected(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [{"close": 1}, {"close": 2}, {"volume": 10}])
    out = Stage08SourceReadinessProfiler(
        str(path), numeric_coverage_threshold=0.5
    ).profile()
    candidates = set(out["groups"][0]["mapping_candidates"])
    assert candidates == {"close"}



def test_profiler_uses_read_only_gateway_without_running_quick_check(tmp_path, monkeypatch):
    path = tmp_path / "central.sqlite3"
    _database(path, [{"close": 10}])

    def forbidden_health_check(self):
        raise AssertionError("full quick_check must not run during source profiling")

    monkeypatch.setattr(Database, "health_check", forbidden_health_check)
    before = path.read_bytes()
    out = Stage08SourceReadinessProfiler(str(path)).profile()

    assert out["database_health"]["integrity"] == "NOT_CHECKED_READ_ONLY_PROFILE"
    assert out["database_health"]["integrity_check_performed"] is False
    assert out["read_only"] is True
    assert out["writes_performed"] is False
    assert path.read_bytes() == before


def test_profiler_supports_history_only_database(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [])
    conn = sqlite3.connect(path)
    conn.execute("DROP TABLE market_observations")
    conn.execute("""
        INSERT INTO market_history_records(
            history_id,instrument_id,symbol,source_id,source_date_raw,source_calendar,
            open_price,high_price,low_price,close_price,volume,adjustment_status,
            raw_json,normalized_json,content_hash,quality_status,batch_id,fetched_at
        ) VALUES(1,'INS-1','نماد','TSETMC','14020101',NULL,10,11,9,10,100,
                 'unknown','{}',?,'history-hash','unverified',1,'2026-12-24T10:00:00+00:00')
    """, (json.dumps({"close_price": 10, "volume": 100}),))
    conn.commit()
    conn.close()

    out = Stage08SourceReadinessProfiler(str(path)).profile()
    assert out["status"] == "SOURCE_PRESENT_MAPPING_REVIEW_REQUIRED"
    assert out["observation_count"] == 0
    assert out["history_record_count"] == 1
    assert out["daily_history"]["table_available"] is True


def test_database_readonly_connection_blocks_mutations_and_does_not_create_missing_db(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [])
    db = Database(path)
    with db.connect_readonly() as conn:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("DELETE FROM market_observations")

    missing = tmp_path / "missing" / "central.sqlite3"
    with pytest.raises(Exception, match="Database not found"):
        Database(missing).connect_readonly()
    assert not missing.parent.exists()


def test_database_execute_preserves_write_support_and_readonly_is_explicit(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [])
    db = Database(path)

    db.execute("CREATE TABLE gateway_write_probe (value TEXT NOT NULL)")
    db.execute("INSERT INTO gateway_write_probe(value) VALUES (?)", ("persisted",))
    assert db.execute("SELECT value FROM gateway_write_probe") == [{"value": "persisted"}]

    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        db.execute_readonly("DELETE FROM gateway_write_probe")

    assert db.execute_readonly("SELECT value FROM gateway_write_probe") == [{"value": "persisted"}]


def test_daily_history_reports_full_table_field_and_quality_coverage(tmp_path):
    path = tmp_path / "central.sqlite3"
    _database(path, [])
    conn = sqlite3.connect(path)
    rows = [
        (1, "INS-1", "نماد", "TSETMC", "14020101", None, 10, 11, 9, 10, 100,
         "unadjusted", "{}", json.dumps({"close_price": 10}), "h1", "accepted", 1,
         "2026-12-24T10:00:00+00:00", "IRR", "shares", "IRR"),
        (2, "INS-1", "نماد", "TSETMC", "14020102", None, 11, 12, 10, 11, 110,
         "unknown", "{}", json.dumps({"close_price": 11}), "h2", "accepted", 1,
         "2026-12-24T10:01:00+00:00", None, None, None),
        (3, "INS-1", "نماد", "TSETMC", "14020103", None, 12, 13, 11, 12, 120,
         "unknown", "{}", json.dumps({"close_price": 12}), "h3", "rejected", 1,
         "2026-12-24T10:02:00+00:00", "IRR", "shares", "IRR"),
    ]
    for row in rows:
        conn.execute("""
            INSERT INTO market_history_records(
              history_id,instrument_id,symbol,source_id,source_date_raw,source_calendar,
              open_price,high_price,low_price,close_price,volume,adjustment_status,
              raw_json,normalized_json,content_hash,quality_status,batch_id,fetched_at,
              price_unit,volume_unit,currency
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, row)
    conn.commit()
    conn.close()

    before = path.read_bytes()
    out = Stage08SourceReadinessProfiler(str(path)).profile()
    history = out["daily_history"]

    assert history["record_count"] == 3
    assert history["coverage_scope"] == "ALL_ROWS_IN_MARKET_HISTORY_RECORDS"
    assert history["field_coverage"]["close_price"] == {
        "present_rows": 3, "missing_rows": 0, "coverage": 1.0
    }
    assert history["field_coverage"]["price_unit"] == {
        "present_rows": 2, "missing_rows": 1, "coverage": round(2 / 3, 6)
    }
    assert history["field_coverage"]["currency"]["present_rows"] == 2
    assert history["quality_status_distribution"] == [
        {"value": "accepted", "row_count": 2},
        {"value": "rejected", "row_count": 1},
    ]
    assert history["adjustment_status_distribution"] == [
        {"value": "unadjusted", "row_count": 1},
        {"value": "unknown", "row_count": 2},
    ]
    assert history["read_only"] is True
    assert out["writes_performed"] is False
    assert path.read_bytes() == before

