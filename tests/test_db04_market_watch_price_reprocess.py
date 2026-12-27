import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import db04_reprocess_market_watch_prices as reprocess


class MarketWatchPriceReprocessTests(unittest.TestCase):
    def test_build_plan_uses_source_native_extremes_not_limits(self):
        rows = [{
            "record_id": 7,
            "source_id": reprocess.TSETMC_SOURCE,
            "dataset_type": "market_watch_current",
            "raw_json": json.dumps({
                "pMax": 500000, "pMin": 1, "pmx": 78511, "pmn": 74555
            }),
            "normalized_json": json.dumps({
                "high_price": 500000, "low_price": 1, "volume": 100,
                "normalization_version": "legacy_v1"
            }),
        }]
        plans, counts = reprocess.build_plan(rows)
        self.assertEqual(counts["updated"], 1)
        normalized = json.loads(plans[0]["new_normalized_json"])
        self.assertEqual(normalized["high_price"], 78511)
        self.assertEqual(normalized["low_price"], 74555)
        self.assertEqual(normalized["volume"], 100)
        self.assertEqual(normalized["normalization_version"], "tsetmc_quote_alias_v2")

    def test_build_plan_skips_missing_or_inconsistent_source_extremes(self):
        base = {
            "record_id": 1, "source_id": reprocess.TSETMC_SOURCE,
            "dataset_type": "market_watch", "normalized_json": "{}"
        }
        rows = [
            {**base, "raw_json": json.dumps({"pMax": 500000, "pMin": 1})},
            {**base, "record_id": 2, "raw_json": json.dumps({"pmx": 10, "pmn": 20})},
            {**base, "record_id": 3, "source_id": "other",
             "raw_json": json.dumps({"pmx": 20, "pmn": 10})},
        ]
        plans, counts = reprocess.build_plan(rows)
        self.assertEqual(plans, [])
        self.assertEqual(counts["skipped_missing_extremes"], 1)
        self.assertEqual(counts["skipped_inconsistent_extremes"], 1)
        self.assertEqual(counts["skipped_source_or_dataset"], 1)

    def test_apply_backs_up_and_preserves_raw_payload_and_content_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db_path = root / "market.sqlite3"
            raw = json.dumps({"pMax": 500000, "pMin": 1, "pmx": 78511, "pmn": 74555})
            normalized = json.dumps({"high_price": 500000, "low_price": 1})
            with sqlite3.connect(db_path) as conn:
                conn.execute("""CREATE TABLE market_data_records (
                    record_id INTEGER PRIMARY KEY, source_id TEXT, dataset_type TEXT,
                    batch_id INTEGER, raw_json TEXT, normalized_json TEXT, content_hash TEXT
                )""")
                conn.execute("""INSERT INTO market_data_records VALUES
                    (1, ?, 'market_watch_current', 3, ?, ?, 'fixed-hash')""",
                    (reprocess.TSETMC_SOURCE, raw, normalized))
            with patch.object(reprocess, "PROJECT_ROOT", root):
                report = reprocess.run(
                    db_path, apply=True, batch_id=3, report_dir=root / "reports"
                )
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["updated_records"], 1)
            self.assertTrue(Path(report["backup_path"]).is_file())
            with sqlite3.connect(db_path) as conn:
                row = conn.execute(
                    "SELECT raw_json,normalized_json,content_hash FROM market_data_records"
                ).fetchone()
            self.assertEqual(row[0], raw)
            self.assertEqual(row[2], "fixed-hash")
            result = json.loads(row[1])
            self.assertEqual(result["high_price"], 78511)
            self.assertEqual(result["low_price"], 74555)
            self.assertEqual(result["normalization_version"], "tsetmc_quote_alias_v2")


if __name__ == "__main__":
    unittest.main()
