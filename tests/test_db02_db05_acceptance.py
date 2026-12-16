import tempfile
import unittest
from pathlib import Path

from scripts.db02_db05_operational_sync import (
    finish_history_checkpoint,
    history_data_quality_acceptance,
    history_ingestion_acceptance,
    select_history_candidates,
    start_history_checkpoint,
)
from src.core.database import Database
from src.data.service import DataService


class HistoryIngestionAcceptanceTests(unittest.TestCase):
    INSTRUMENTS = 4655

    def complete_history_coverage(self):
        return {
            "target_instruments": self.INSTRUMENTS,
            "instruments_with_history": self.INSTRUMENTS,
            "instruments_without_history": 0,
            "records": 4655,
            "invalid_source_date_rows": 0,
            "duplicate_instrument_date_groups": 0,
        }

    def complete_checkpoint_coverage(self):
        return {
            "total_instruments": self.INSTRUMENTS,
            "completed_instruments": self.INSTRUMENTS,
            "pending_instruments": 0,
        }

    def complete_batch(self):
        return {
            "eligible": 5,
            "attempted": 5,
            "completed_instruments": 5,
            "errors": [],
            "rejected": 0,
            "incomplete": 0,
        }

    def test_limited_sample_cannot_pass_global_history_acceptance(self):
        history = self.complete_batch()
        checkpoints = {
            "total_instruments": self.INSTRUMENTS,
            "completed_instruments": 5,
            "pending_instruments": self.INSTRUMENTS - 5,
        }
        self.assertFalse(history_ingestion_acceptance(
            True, 0, history, checkpoints, self.INSTRUMENTS,
            self.complete_history_coverage(),
        ))

    def test_resumed_final_batch_passes_only_with_full_persisted_history(self):
        self.assertTrue(history_ingestion_acceptance(
            True, 0, self.complete_batch(), self.complete_checkpoint_coverage(),
            self.INSTRUMENTS, self.complete_history_coverage(),
        ))

    def test_complete_checkpoints_do_not_hide_missing_market_history_rows(self):
        coverage = self.complete_history_coverage()
        coverage["instruments_with_history"] -= 1
        coverage["instruments_without_history"] = 1
        self.assertFalse(history_ingestion_acceptance(
            True, 0, self.complete_batch(), self.complete_checkpoint_coverage(),
            self.INSTRUMENTS, coverage,
        ))

    def test_invalid_dates_duplicates_fk_or_incomplete_rows_block_acceptance(self):
        history = self.complete_batch()
        coverage = self.complete_history_coverage()
        history["incomplete"] = 1
        self.assertFalse(history_ingestion_acceptance(
            True, 0, history, self.complete_checkpoint_coverage(),
            self.INSTRUMENTS, coverage,
        ))
        history["incomplete"] = 0
        coverage["invalid_source_date_rows"] = 1
        self.assertFalse(history_ingestion_acceptance(
            True, 0, history, self.complete_checkpoint_coverage(),
            self.INSTRUMENTS, coverage,
        ))
        coverage["invalid_source_date_rows"] = 0
        coverage["duplicate_instrument_date_groups"] = 1
        self.assertFalse(history_ingestion_acceptance(
            True, 0, history, self.complete_checkpoint_coverage(),
            self.INSTRUMENTS, coverage,
        ))
        coverage["duplicate_instrument_date_groups"] = 0
        coverage["records"] = self.INSTRUMENTS - 1
        self.assertFalse(history_ingestion_acceptance(
            True, 0, history, self.complete_checkpoint_coverage(),
            self.INSTRUMENTS, coverage,
        ))
        coverage["records"] = self.INSTRUMENTS
        self.assertFalse(history_ingestion_acceptance(
            True, 1, history, self.complete_checkpoint_coverage(),
            self.INSTRUMENTS, coverage,
        ))


class HistoryDataQualityAcceptanceTests(unittest.TestCase):
    def complete_quality_coverage(self):
        return {
            "table_available": True,
            "unknown_unit_rows": 0,
            "unknown_adjustment_rows": 0,
            "incomplete_quality_rows": 0,
            "trading_calendar_gap_analysis": "VERIFIED_NO_GAPS",
        }

    def test_full_quality_requires_verified_units_adjustments_and_calendar(self):
        self.assertTrue(history_data_quality_acceptance(self.complete_quality_coverage()))

    def test_any_unverified_data_quality_dimension_blocks_full_acceptance(self):
        for field in (
            "unknown_unit_rows",
            "unknown_adjustment_rows",
            "incomplete_quality_rows",
        ):
            coverage = self.complete_quality_coverage()
            coverage[field] = 1
            self.assertFalse(history_data_quality_acceptance(coverage), field)

        coverage = self.complete_quality_coverage()
        coverage["trading_calendar_gap_analysis"] = "AWAITING_VERIFIED_CALENDAR"
        self.assertFalse(history_data_quality_acceptance(coverage))

    def test_missing_history_table_blocks_full_acceptance(self):
        coverage = self.complete_quality_coverage()
        coverage["table_available"] = False
        self.assertFalse(history_data_quality_acceptance(coverage))


class DailyHistoryValidationTests(unittest.TestCase):
    def test_invalid_ohlc_order_is_persisted_as_incomplete(self):
        temp = tempfile.TemporaryDirectory()
        try:
            db = Database(Path(temp.name) / "market.sqlite3")
            db.initialize(Path(__file__).resolve().parents[1] / "database" / "schema")
            service = DataService(db=db)
            service.register_default_sources()
            service._upsert_instrument(
                {"insCode": "INS-OHLC", "lva": "OHLC", "lvc": "OHLC Test"},
                "tsetmc_cdn_unofficial",
            )
            result = service._persist_daily_history_records("INS-OHLC", [{
                "dEven": "14030101",
                "priceFirst": 100,
                "priceMax": 99,
                "priceMin": 90,
                "pClosing": 105,
                "qTotTran5J": 1000,
            }])
            self.assertEqual(result["inserted"], 1)
            self.assertEqual(result["incomplete"], 1)
            self.assertEqual(result["status"], "partial")
            row = db.execute(
                "SELECT quality_status FROM market_history_records "
                "WHERE instrument_id='INS-OHLC'"
            )[0]
            self.assertEqual(row["quality_status"], "incomplete")
            issue = db.execute(
                "SELECT issue_code FROM market_data_quality_issues "
                "WHERE issue_code='DAILY_BAR_OHLC_INCONSISTENT'"
            )[0]
            self.assertEqual(issue["issue_code"], "DAILY_BAR_OHLC_INCONSISTENT")
        finally:
            temp.cleanup()

class HistoryCandidateSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = Database(self.root / "behzad.sqlite3")
        self.db.initialize(Path(__file__).resolve().parents[1] / "database" / "schema")
        self.data = DataService(db=self.db)
        self.data.register_default_sources()
        for ins_code, symbol in (("INS-A", "AAA"), ("INS-B", "BBB")):
            self.data._upsert_instrument(
                {"insCode": ins_code, "lva": symbol, "lvc": f"Company {symbol}"},
                "tsetmc_cdn_unofficial",
            )

    def tearDown(self):
        self.temp.cleanup()

    def checkpoint_completed(self, instrument_id):
        start_history_checkpoint(self.db, instrument_id)
        finish_history_checkpoint(
            self.db, instrument_id, status="completed",
            records_received=1, source_dates=["14030101"],
        )

    def test_completed_checkpoint_without_persisted_history_is_retried(self):
        self.checkpoint_completed("INS-A")
        self.assertEqual(
            select_history_candidates(self.db), ["INS-A", "INS-B"]
        )

    def test_only_completed_checkpoint_with_persisted_history_is_skipped(self):
        self.data._persist_daily_history_records("INS-A", [{
            "dEven": "14030101",
            "priceFirst": 100,
            "priceMax": 110,
            "priceMin": 95,
            "pClosing": 105,
            "qTotTran5J": 1000,
        }])
        self.checkpoint_completed("INS-A")
        self.checkpoint_completed("INS-B")
        # Remove the persisted row for INS-B while leaving its stale checkpoint.
        with self.db.connect() as conn, conn:
            conn.execute(
                "DELETE FROM market_history_records WHERE instrument_id=?",
                ("INS-B",),
            )
        self.assertEqual(
            select_history_candidates(self.db), ["INS-B"]
        )


if __name__ == "__main__":
    unittest.main()
