import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from src.core.database import Database
from src.ai_ecosystem.project_integration import Stage08ProjectIntegration
from src.ai_ecosystem.project_dashboard import dashboard_snapshot


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database" / "schema"


class Stage08DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "stage08.sqlite3"
        db = Database(self.db_path)
        db.initialize(MIGRATIONS)
        self.integration = Stage08ProjectIntegration(
            database_path=self.db_path, project_root=ROOT
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_dashboard_snapshot_uses_only_read_only_database_queries(self):
        with patch.object(Database, "execute", side_effect=AssertionError("read/write query path must not be used")):
            snapshot = dashboard_snapshot(self.integration)
        self.assertEqual(snapshot["model_count"], 0)

    def test_dashboard_limit_is_bounded(self):
        for limit in (0, 501, True, 1.5):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                dashboard_snapshot(self.integration, limit=limit)

    def test_persistent_api_health_uses_read_only_profile(self):
        try:
            from src.ai_ecosystem.serving import project_app
        except RuntimeError:
            self.skipTest("FastAPI server profile is not installed in the base test environment")
        with patch("src.ai_ecosystem.serving.project_app.Stage08ProjectIntegration",
                   return_value=self.integration):
            with patch.object(Database, "health_check",
                              side_effect=AssertionError("write-capable health check must not be used")):
                payload = project_app.health()
        self.assertEqual(payload["database"], "central_sqlite")
        self.assertEqual(payload["integrity"], "NOT_CHECKED_READ_ONLY_PROFILE")
        self.assertFalse(payload["integrity_check_performed"])

    def test_dashboard_exposes_feature_drift_and_research_lifecycle(self):
        self.integration.service.save("ai", "model-beta", "ml_model_run", {
            "model_name": "model-beta",
            "model_version": "2.0.0",
            "status": "chronological_holdout_evaluated",
            "metrics": {"rmse": 1.2},
            "dataset": {"dataset_hash": "b" * 64},
            "run_id": "run-beta",
        })
        self.integration.service.save("ai", "model-beta", "ml_feature_monitoring", {
            "model_name": "model-beta",
            "observed_at": "2026-12-25T10:00:00+00:00",
            "assessment": {
                "status": "warning",
                "feature_count": 1,
                "checks": {"close_return": {"level": "warning", "psi": 0.12}},
            },
        })
        self.integration.service.save("ai", "model-beta", "ml_model_lifecycle", {
            "event_type": "promoted",
            "active_run_id": "run-beta",
            "status": "champion_for_research_serving",
            "event_at": "2026-12-25T10:01:00+00:00",
        })
        self.integration.service.save("ai", "model-beta", "ml_model_lifecycle", {
            "event_type": "candidate_assessed",
            "candidate_run_id": "run-next",
            "release_gate": {"status": "BLOCKED", "reasons": ["source_not_authorized"]},
            "event_at": "2026-12-25T10:02:00+00:00",
        })
        model = dashboard_snapshot(self.integration)["models"][0]
        self.assertEqual(model["lifecycleStatus"], "champion_for_research_serving")
        self.assertTrue(model["isActiveResearchChampion"])
        self.assertEqual(model["releaseGate"]["status"], "BLOCKED")
        self.assertEqual(model["featureDrift"]["status"], "warning")
        self.assertEqual(model["alerts"][0]["feature"], "close_return")
        self.assertEqual(model["lastMonitoredAt"], "2026-12-25T10:00:00+00:00")

    def test_dashboard_uses_latest_persisted_monitoring_alerts(self):
        self.integration.service.save("ai", "model-alpha", "ml_model_run", {
            "model_name": "model-alpha",
            "model_version": "1.0.0",
            "status": "chronological_holdout_evaluated",
            "metrics": {"rmse": 12.5},
            "dataset": {"dataset_hash": "abc123"},
            "run_id": "run-1",
        })
        self.integration.service.save("ai", "model-alpha", "ml_monitoring", {
            "model_name": "model-alpha",
            "observed_at": "2026-12-16T10:00:00+00:00",
            "assessment": {
                "alert_count": 1,
                "checks": {
                    "rmse": {"status": "alert"},
                    "r2": {"status": "ok"},
                },
            },
        })
        snapshot = dashboard_snapshot(self.integration)
        self.assertEqual(snapshot["model_count"], 1)
        model = snapshot["models"][0]
        self.assertEqual(model["modelId"], "model-alpha")
        self.assertEqual(model["alerts"], [{
            "type": "metric_degradation",
            "severity": "warning",
            "feature": "rmse",
        }])
        self.assertEqual(model["lastMonitoredAt"], "2026-12-16T10:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
