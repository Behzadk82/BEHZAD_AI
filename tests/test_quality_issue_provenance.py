import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.data.service import DataService


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database" / "schema"


class QualityIssueProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.temp.name) / "quality.sqlite3")
        self.db.initialize(MIGRATIONS)
        self.service = DataService(db=self.db)
        self.service.register_default_sources()
        self.instrument_id = "10000000000000002"
        self.service._upsert_instrument({
            "insCode": self.instrument_id,
            "lva": "نمادکیفیت",
            "lvc": "شرکت کیفیت",
        }, "tsetmc_cdn_unofficial")

    def tearDown(self):
        self.temp.cleanup()

    def test_quality_report_backfills_exact_instrument_source_provenance(self):
        with self.db.connect() as conn:
            conn.execute(
                """INSERT INTO data_quality_issues(
                    issue_id, source_id, entity_type, entity_key, issue_code,
                    severity, details_json, detected_at, resolved_at
                ) VALUES(?, NULL, 'instrument', ?, 'activity_status_unknown',
                         'warning', '{}', '2026-12-16T00:00:00+00:00', NULL)""",
                ("legacy-issue", self.instrument_id),
            )
        self.service.quality_report(stale_minutes=10000)
        rows = self.db.execute(
            "SELECT source_id FROM data_quality_issues WHERE issue_id=?",
            ("legacy-issue",),
        )
        self.assertEqual(rows[0]["source_id"], "tsetmc_cdn_unofficial")


if __name__ == "__main__":
    unittest.main()
