import unittest

from scripts.db02_db05_operational_sync import history_ingestion_acceptance


class HistoryIngestionAcceptanceTests(unittest.TestCase):
    def test_limited_sample_cannot_pass_global_history_acceptance(self):
        history = {
            "eligible": 4655,
            "attempted": 5,
            "completed_instruments": 5,
            "errors": [],
            "rejected": 0,
            "incomplete": 0,
        }
        coverage = {
            "completed_instruments": 5,
            "pending_instruments": 4650,
        }
        self.assertFalse(history_ingestion_acceptance(True, 0, history, coverage, 4655))

    def test_resumed_final_batch_can_pass_when_all_prior_checkpoints_are_complete(self):
        history = {
            "eligible": 5,
            "attempted": 5,
            "completed_instruments": 5,
            "errors": [],
            "rejected": 0,
            "incomplete": 0,
        }
        coverage = {
            "completed_instruments": 4655,
            "pending_instruments": 0,
        }
        self.assertTrue(history_ingestion_acceptance(True, 0, history, coverage, 4655))

    def test_fk_or_incomplete_rows_block_acceptance(self):
        history = {
            "eligible": 1,
            "attempted": 1,
            "completed_instruments": 1,
            "errors": [],
            "rejected": 0,
            "incomplete": 1,
        }
        coverage = {"completed_instruments": 4655, "pending_instruments": 0}
        self.assertFalse(history_ingestion_acceptance(True, 0, history, coverage, 4655))
        history["incomplete"] = 0
        self.assertFalse(history_ingestion_acceptance(True, 1, history, coverage, 4655))


if __name__ == "__main__":
    unittest.main()
