import unittest

from scripts.db02_db05_operational_sync import history_ingestion_acceptance


class HistoryIngestionAcceptanceTests(unittest.TestCase):
    INSTRUMENTS = 4655

    def complete_history_coverage(self):
        return {
            "target_instruments": self.INSTRUMENTS,
            "instruments_with_history": self.INSTRUMENTS,
            "instruments_without_history": 0,
            "records": 3133,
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
        self.assertFalse(history_ingestion_acceptance(
            True, 1, history, self.complete_checkpoint_coverage(),
            self.INSTRUMENTS, coverage,
        ))


if __name__ == "__main__":
    unittest.main()
