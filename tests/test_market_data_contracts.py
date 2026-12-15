import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.core.market_data_contracts import (
    ContractError,
    MarketDataContractService,
)


class MarketDataContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "test.sqlite3"
        self.service = MarketDataContractService(self.db)
        self.service.register_source(
            "test_source",
            "Test Source",
            declared_price_unit=None,
            declared_volume_unit=None,
        )

    def tearDown(self):
        self.temp.cleanup()

    def sample(self):
        return {
            "source_id": "test_source",
            "instrument_id": "instrument-001",
            "observed_at": "2026-12-11T10:00:00+03:30",
            "interval_code": "1d",
            "open": 100,
            "high": 115,
            "low": 95,
            "close": 110,
            "volume": 5000,
            "value": None,
            "price_unit": None,
            "volume_unit": None,
            "adjustment_status": "unknown",
            "currency": None,
            "raw_payload": {"original": "payload", "source_value": 110},
        }

    def test_source_registration(self):
        status = self.service.source_status("test_source")
        self.assertIsNotNone(status)
        self.assertEqual(status["records_total"], 0)

    def test_ingestion_preserves_raw_payload(self):
        result = self.service.ingest_record(self.sample())
        self.assertEqual(result["status"], "inserted")
        saved = self.service.get_record(result["record_hash"])
        raw = json.loads(saved["raw_payload"])
        self.assertEqual(raw["original"], "payload")
        self.assertIsNone(saved["price_unit"])
        self.assertEqual(saved["adjustment_status"], "unknown")

    def test_duplicate_is_idempotent(self):
        first = self.service.ingest_record(self.sample())
        second = self.service.ingest_record(self.sample())
        self.assertEqual(first["status"], "inserted")
        self.assertEqual(second["status"], "duplicate")
        self.assertEqual(first["record_hash"], second["record_hash"])

    def test_unknown_source_rejected(self):
        record = self.sample()
        record["source_id"] = "not_registered"
        with self.assertRaises(ContractError):
            self.service.ingest_record(record)

    def test_missing_instrument_id_rejected(self):
        record = self.sample()
        record["instrument_id"] = None
        with self.assertRaises(ContractError):
            self.service.ingest_record(record)

    def test_timezone_required(self):
        record = self.sample()
        record["observed_at"] = "2026-12-11T10:00:00"
        with self.assertRaises(ContractError):
            self.service.ingest_record(record)

    def test_invalid_numeric_rejected(self):
        record = self.sample()
        record["close"] = float("nan")
        with self.assertRaises(ContractError):
            self.service.ingest_record(record)

    def test_quality_warning_for_invalid_ohlc_relationship(self):
        record = self.sample()
        record["high"] = 90
        result = self.service.ingest_record(record)
        self.assertEqual(result["quality_status"], "warning")
        self.assertIn("high_below_low", result["quality_issues"])

    def test_negative_volume_flagged(self):
        record = self.sample()
        record["volume"] = -10
        result = self.service.ingest_record(record)
        self.assertEqual(result["quality_status"], "warning")
        self.assertIn("negative_volume", result["quality_issues"])

    def test_source_counts(self):
        self.service.ingest_record(self.sample())
        status = self.service.source_status("test_source")
        self.assertEqual(status["records_total"], 1)

    def test_unknown_adjustment_value_rejected(self):
        record = self.sample()
        record["adjustment_status"] = "assumed_adjusted"
        with self.assertRaises(ContractError):
            self.service.ingest_record(record)


if __name__ == "__main__":
    unittest.main()
