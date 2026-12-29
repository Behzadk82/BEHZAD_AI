import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from src.core.database import Database
from pathlib import Path

from src.core.market_data_service import MarketDataService


class MarketDataServiceQualityLinkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "market.sqlite3"
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE market_data_source_status (
                    source_id TEXT PRIMARY KEY, source_name TEXT NOT NULL,
                    source_type TEXT NOT NULL, enabled INTEGER NOT NULL,
                    last_attempt_at TEXT, last_success_at TEXT,
                    last_status TEXT, last_error TEXT, metadata_json TEXT NOT NULL
                );
                CREATE TABLE market_data_batches (
                    batch_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_id TEXT NOT NULL, dataset_type TEXT NOT NULL,
                    started_at TEXT NOT NULL, completed_at TEXT,
                    record_count INTEGER NOT NULL DEFAULT 0,
                    inserted_count INTEGER NOT NULL DEFAULT 0,
                    duplicate_count INTEGER NOT NULL DEFAULT 0,
                    rejected_count INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL, metadata_json TEXT NOT NULL
                );
                CREATE TABLE market_data_records (
                    record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    instrument_id TEXT, symbol TEXT NOT NULL, dataset_type TEXT NOT NULL,
                    observation_time TEXT, received_at TEXT NOT NULL,
                    source_id TEXT NOT NULL, source_record_id TEXT,
                    raw_json TEXT NOT NULL, normalized_json TEXT NOT NULL,
                    content_hash TEXT NOT NULL UNIQUE, quality_status TEXT NOT NULL,
                    adjustment_status TEXT, unit_metadata_json TEXT NOT NULL,
                    batch_id INTEGER NOT NULL
                );
                CREATE TABLE market_data_quality_issues (
                    issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    record_id INTEGER, batch_id INTEGER NOT NULL,
                    instrument_id TEXT, issue_code TEXT NOT NULL,
                    severity TEXT NOT NULL, field_name TEXT,
                    details_json TEXT NOT NULL, detected_at TEXT NOT NULL,
                    resolved_at TEXT
                );
            """)
        self.service = MarketDataService(self.db_path)
        self.service.register_source("src", "Test source", "market_data")

    def tearDown(self):
        self.temp.cleanup()

    def test_market_data_service_reads_through_readonly_gateway(self):
        database = Database(self.db_path, busy_timeout_ms=30000)
        with patch.object(
            database, "execute_readonly", wraps=database.execute_readonly
        ) as execute_readonly:
            service = MarketDataService(database)
            service.quality_report()
            self.assertEqual(service.database_path, str(database.path))
            execute_readonly.assert_called_once()

    def test_constraint_failure_is_not_misclassified_as_duplicate(self):
        result = self.service.ingest("src", "daily", [{
            "instrument_id": "INS-BAD", "symbol": None,
            "observation_time": "2026-12-16T10:00:00+03:30",
            "source_record_id": "raw-bad",
        }])
        self.assertEqual(result["inserted"], 0)
        self.assertEqual(result["duplicates"], 0)
        self.assertEqual(result["rejected"], 1)
        with sqlite3.connect(self.db_path) as conn:
            issue = conn.execute(
                "SELECT issue_code, severity FROM market_data_quality_issues"
            ).fetchone()
        self.assertEqual(issue, ("INSERT_CONSTRAINT_VIOLATION", "error"))
        with sqlite3.connect(self.db_path) as conn:
            batch_status = conn.execute(
                "SELECT status FROM market_data_batches"
            ).fetchone()[0]
            source_status = conn.execute(
                "SELECT last_status, last_success_at, last_error "
                "FROM market_data_source_status WHERE source_id='src'"
            ).fetchone()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(batch_status, "failed")
        self.assertEqual(source_status[0], "failed")
        self.assertIsNone(source_status[1])
        self.assertIn("1 rejected rows", source_status[2])

    def test_duplicate_incomplete_record_does_not_attach_issue_to_next_record(self):
        incomplete = {
            "instrument_id": "INS-1", "symbol": "AAA",
            "observation_time": None, "source_record_id": "raw-1",
        }
        complete = {
            "instrument_id": "INS-2", "symbol": "BBB",
            "observation_time": "2026-12-16T10:00:00+03:30",
            "source_record_id": "raw-2",
        }
        result = self.service.ingest("src", "daily", [incomplete, incomplete, complete])
        self.assertEqual(result["inserted"], 2)
        self.assertEqual(result["duplicates"], 1)
        with sqlite3.connect(self.db_path) as conn:
            issues = conn.execute(
                "SELECT record_id, issue_code FROM market_data_quality_issues "
                "WHERE issue_code='MISSING_OBSERVATION_TIME'"
            ).fetchall()
            complete_id = conn.execute(
                "SELECT record_id FROM market_data_records WHERE instrument_id='INS-2'"
            ).fetchone()[0]
        self.assertEqual(len(issues), 1)
        self.assertNotEqual(issues[0][0], complete_id)
        self.assertEqual(issues[0][1], "MISSING_OBSERVATION_TIME")


if __name__ == "__main__":
    unittest.main()
