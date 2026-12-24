from __future__ import annotations

import unittest

from src.ai_ecosystem.evaluation.splits import chronological_holdout


class ChronologicalHoldoutTests(unittest.TestCase):
    def test_gap_rows_are_excluded_between_train_and_test(self):
        X = [[i] for i in range(10)]
        y = list(range(10))
        result = chronological_holdout(X, y, test_fraction=0.3, gap=2)
        self.assertEqual(result["train_indices"], [0, 1, 2, 3, 4, 5, 6])
        self.assertEqual(result["gap_indices"], [7, 8])
        self.assertEqual(result["test_indices"], [9])
        self.assertEqual(result["X_test"], [[9]])
        self.assertTrue(result["leakage_guard"])

    def test_gap_must_leave_at_least_one_test_row(self):
        with self.assertRaises(ValueError):
            chronological_holdout([[i] for i in range(5)], list(range(5)), gap=4)

    def test_gap_rejects_booleans_and_negative_values(self):
        for gap in (True, -1, 1.5):
            with self.subTest(gap=gap):
                with self.assertRaises(ValueError):
                    chronological_holdout([[i] for i in range(8)], list(range(8)), gap=gap)


if __name__ == "__main__":
    unittest.main()
