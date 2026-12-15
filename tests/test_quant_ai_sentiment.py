import tempfile
import unittest
from pathlib import Path
from src.quant_ai_sentiment import engine as e
from src.quant_ai_sentiment.service import QuantAISentimentService
from src.core.database import Database


class EngineTests(unittest.TestCase):
    def test_statistics(self):
        self.assertAlmostEqual(e.mean([1, 2, 3]), 2)
        self.assertAlmostEqual(e.correlation([1, 2, 3], [2, 4, 6]), 1)
        self.assertEqual(e.detect_outliers_zscore([1, 1, 1, 20], 1), [3])

    def test_returns_and_risk(self):
        r = e.returns([100, 110, 99])
        self.assertAlmostEqual(r[0], .1)
        self.assertLessEqual(e.max_drawdown([100, 120, 90]), -.24)
        self.assertIsNotNone(e.sharpe_ratio([.01, .02, -.01]))

    def test_regression_and_forecast(self):
        model = e.linear_regression([1, 2, 3], [2, 4, 6])
        self.assertAlmostEqual(model["slope"], 2)
        self.assertAlmostEqual(model["r_squared"], 1)
        self.assertAlmostEqual(e.moving_average_forecast([1, 2, 3, 4], 2), 3.5)

    def test_time_split_and_metrics(self):
        a, b = e.time_split(list(range(10)), .2)
        self.assertEqual((len(a), len(b)), (8, 2))
        self.assertAlmostEqual(e.rmse([1, 2], [1, 3]), 2**-.5)
        self.assertEqual(e.classification_metrics([1, 0, 1], [1, 1, 0])["tp"], 1)

    def test_clustering_and_bayes(self):
        self.assertEqual(len(e.kmeans_1d([1, 2, 10, 11], 2)["labels"]), 4)
        model = e.naive_bayes_text_fit(["good profit", "bad loss"], ["pos", "neg"])
        self.assertEqual(e.naive_bayes_text_predict(model, "good profit"), "pos")

    def test_sentiment(self):
        self.assertGreater(e.sentiment_score("رشد مثبت و سود")["score"], 0)
        self.assertEqual(
            e.classify_news_rule_based("افزایش سرمایه شرکت")["categories"],
            ["capital_action"]
        )

    def test_bootstrap_montecarlo(self):
        self.assertEqual(len(e.monte_carlo_terminal_values(100, [.01, -.01], 20, 5)), 20)
        self.assertIn("ci_2_5", e.bootstrap_mean([1, 2, 3], 100))

    def test_more_quant_methods(self):
        self.assertEqual(len(e.rolling_correlation([1, 2, 3], [2, 4, 6], 2)), 2)
        self.assertEqual(len(e.seasonal_average([1, 2, 3, 4], 2)), 2)
        self.assertEqual(len(e.event_study_returns([.1, .2, .1], [1], 1)), 1)
        self.assertIn("warning", e.cointegration_spread_proxy([2, 4, 6], [1, 2, 3]))


class PersistenceTests(unittest.TestCase):
    def test_shared_database_migration_and_save(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root/"database/schema").mkdir(parents=True)
            migration = Path(__file__).resolve().parents[1]/"database/schema/0006_quant_ai_sentiment.sql"
            (root/"database/schema/0006_quant_ai_sentiment.sql").write_text(migration.read_text())
            db = Database(root/"database/test.sqlite3")
            db.initialize(root/"database/schema")
            svc = QuantAISentimentService(db)
            saved = svc.save("quant", "TEST", "summary", {"mean": 2})
            self.assertEqual(saved["domain"], "quant")
            self.assertEqual(svc.history("quant", "TEST")[0]["payload"], {"mean": 2})


if __name__ == "__main__":
    unittest.main()
