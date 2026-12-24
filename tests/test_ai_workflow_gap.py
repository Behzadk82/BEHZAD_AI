from __future__ import annotations

import unittest

from src.ai_ecosystem.workflows import train_chronological


class MeanRegressor:
    def fit(self, X, y):
        self.mean = sum(y) / len(y)
        return self

    def predict(self, X):
        return [self.mean for _ in X]


class ChronologicalWorkflowGapTests(unittest.TestCase):
    def test_training_workflow_exposes_and_applies_purged_gap(self):
        X = [[float(i)] for i in range(20)]
        y = [float(i + 1) for i in range(20)]
        result = train_chronological(
            MeanRegressor(), X, y, test_fraction=0.25, gap=2,
            feature_names=["close"],
        )
        split = result["split"]
        self.assertEqual(split["gap"], 2)
        self.assertEqual(split["gap_indices"], [15, 16])
        self.assertEqual(split["test_indices"], [17, 18, 19])
        self.assertLess(max(split["train_indices"]), min(split["test_indices"]))


if __name__ == "__main__":
    unittest.main()
