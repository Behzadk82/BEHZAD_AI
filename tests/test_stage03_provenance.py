import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.core.database import Database
from src.technical_analysis.catalog import OUTPUT_CAPABILITY_IDS
from src.technical_analysis.provenance import (
    TechnicalProvenanceError, validate_provenance, input_data_hash,
    attach_output_lineage,
)
from src.technical_analysis.service import TechnicalAnalysisService
from src.technical_analysis.engine import analyze_price_action


VALID = {
    "data_id": "DATA-TEST-0001",
    "source_id": "SOURCE-TEST-FIXTURE",
    "source_timestamp": "2026-01-02T10:00:00+00:00",
    "input_period": {"start": "2025-12-01", "end": "2026-01-02"},
    "source_status": "test_fixture",
}


class Stage03ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.high = [16, 18, 20, 19, 25, 24, 35, 32, 40, 36, 38]
        self.low = [15, 10, 14, 13, 22, 21, 28, 26, 30, 32, 34]
        self.open_ = [x + 0.5 for x in self.low]
        self.close = [15.5, 14, 17, 16, 23.5, 22.5, 31.5, 29, 37, 34, 36]
        self.volume = [100 + i for i in range(len(self.close))]

    def test_provenance_validation(self):
        self.assertEqual(validate_provenance(VALID)["data_id"], "DATA-TEST-0001")

    def test_missing_provenance_rejected(self):
        with self.assertRaises(TechnicalProvenanceError):
            validate_provenance(None)

    def test_timestamp_must_be_timezone_aware(self):
        bad = dict(VALID, source_timestamp="2026-01-02T10:00:00")
        with self.assertRaises(TechnicalProvenanceError):
            validate_provenance(bad)

    def test_input_period_order_checked(self):
        bad = dict(VALID, input_period={"start": "2026-02-01", "end": "2026-01-01"})
        with self.assertRaises(TechnicalProvenanceError):
            validate_provenance(bad)

    def test_source_status_cannot_claim_unverified_as_verified(self):
        bad = dict(VALID, source_status="verified")
        with self.assertRaises(TechnicalProvenanceError):
            validate_provenance(bad)

    def test_each_output_gets_data_source_time_and_period_lineage(self):
        result = analyze_price_action(
            self.open_, self.high, self.low, self.close, self.volume,
            left=1, right=1, short_window=2, medium_window=3, long_window=4,
        )
        metadata = validate_provenance(VALID)
        expected_keys = set(result) - {"data_points", "volume_available", "trading_signal"}
        digest = input_data_hash(self.open_, self.high, self.low, self.close, self.volume)
        traced = attach_output_lineage(result, metadata, "1d", digest)
        self.assertEqual(traced["lineage"]["input_hash"], digest)
        self.assertEqual(set(traced["output_lineage"]), expected_keys)
        for key, item in traced["output_lineage"].items():
            self.assertIn(key, OUTPUT_CAPABILITY_IDS)
            self.assertEqual(item["data_id"], VALID["data_id"])
            self.assertEqual(item["source_id"], VALID["source_id"])
            self.assertEqual(item["input_period"], VALID["input_period"])
            self.assertEqual(len(item["output_hash"]), 64)

    def _service_with_test_db(self, path):
        conn = sqlite3.connect(path)
        conn.executescript("""
        CREATE TABLE instruments(instrument_id TEXT PRIMARY KEY);
        CREATE TABLE technical_analysis_runs(
            analysis_id TEXT PRIMARY KEY, instrument_id TEXT NOT NULL, timeframe TEXT NOT NULL,
            analysis_type TEXT NOT NULL, data_hash TEXT NOT NULL, result_json TEXT NOT NULL,
            created_at TEXT NOT NULL, FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
            UNIQUE(instrument_id,timeframe,analysis_type,data_hash));
        INSERT INTO instruments(instrument_id) VALUES('INS-TEST-1');
        """)
        conn.commit(); conn.close()
        service = TechnicalAnalysisService.__new__(TechnicalAnalysisService)
        service.db = Database(path)
        return service

    def test_service_persists_analysis_and_provenance_in_same_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "test.sqlite3")
            service = self._service_with_test_db(db_path)
            result = service.analyze(
                "INS-TEST-1", "1d", self.open_, self.high, self.low, self.close,
                self.volume, left=1, right=1, short_window=2, medium_window=3,
                long_window=4, provenance=VALID,
            )
            self.assertTrue(result["persisted"])
            self.assertTrue(result["analysis_id"])
            rows = service.history("INS-TEST-1", "1d")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["provenance"]["data_id"], "DATA-TEST-0001")
            self.assertIn("output_lineage", rows[0]["result"])

    def test_service_requires_provenance_even_when_not_persisting(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = self._service_with_test_db(str(Path(tmp) / "test.sqlite3"))
            with self.assertRaises(TechnicalProvenanceError):
                service.analyze(
                    "INS-TEST-1", "1d", self.open_, self.high, self.low, self.close,
                    persist=False, left=1, right=1, short_window=2, medium_window=3,
                    long_window=4,
                )


if __name__ == "__main__":
    unittest.main()
