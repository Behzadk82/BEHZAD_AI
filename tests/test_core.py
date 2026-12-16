import tempfile
import unittest
from pathlib import Path
from src.core.database import Database, DatabaseError
from src.core.orchestrator import Orchestrator

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database" / "schema"

class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "central.sqlite3"
        self.db = Database(self.db_path)

    def tearDown(self):
        self.temp.cleanup()

    def test_initialize_creates_one_database_and_applies_migration(self):
        applied = self.db.initialize(MIGRATIONS)
        base_migrations = ["0001_core.sql", "0002_market_data.sql", "0003_indicators.sql", "0004_technical_analysis.sql", "0005_fundamental_valuation_macro.sql", "0006_quant_ai_sentiment.sql", "0007_market_industry_events.sql", "0008_named_indicator_outputs.sql", "0009_stage01_02_reference_and_data_contracts.sql", "0010_codal_structured_extraction.sql", "0011_codal_canonical_concept_mapping.sql", "0012_codal_document_identity_linkage.sql", "0013_macro_economic_data.sql", "0014_quantitative_model_runs.sql"]
        self.assertEqual(applied[:14], base_migrations)
        self.assertTrue(self.db_path.exists())
        self.assertTrue(self.db.health_check()["ok"])
        self.assertEqual(self.db.health_check()["migration_count"], len(list(MIGRATIONS.glob('*.sql'))))

    def test_initialize_is_idempotent(self):
        self.db.initialize(MIGRATIONS)
        self.assertEqual(self.db.initialize(MIGRATIONS), [])
        self.assertEqual(self.db.health_check()["migration_count"], len(list(MIGRATIONS.glob("*.sql"))))

    def test_failed_migration_rolls_back_schema_and_history(self):
        migration_dir = Path(self.temp.name) / "migrations"
        migration_dir.mkdir()
        (migration_dir / "0001_broken.sql").write_text(
            "CREATE TABLE should_rollback (id INTEGER PRIMARY KEY);\\n"
            "THIS IS NOT VALID SQL;\\n",
            encoding="utf-8",
        )
        with self.assertRaises(DatabaseError):
            self.db.initialize(migration_dir)

        tables = {row["name"] for row in self.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        self.assertNotIn("should_rollback", tables)
        self.assertEqual(
            self.db.execute("SELECT COUNT(*) AS n FROM schema_migrations")[0]["n"],
            0,
        )

    def test_core_tables_exist(self):
        self.db.initialize(MIGRATIONS)
        names = {row["name"] for row in self.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        self.assertTrue({"schema_migrations", "app_metadata", "audit_log"} <= names)

    def test_backup_is_readable(self):
        self.db.initialize(MIGRATIONS)
        backup = self.db.backup(Path(self.temp.name) / "backups")
        self.assertTrue(backup.exists())
        import sqlite3
        with sqlite3.connect(str(backup)) as conn:
            self.assertEqual(conn.execute("PRAGMA quick_check").fetchone()[0], "ok")

    def test_health_before_init_is_false(self):
        self.assertFalse(self.db.health_check()["ok"])

    def test_orchestrator_reports_database(self):
        self.db.initialize(MIGRATIONS)
        report = Orchestrator(self.db).health_report()
        self.assertTrue(report["ok"])
        self.assertIn("central_database", report["components"])

if __name__ == "__main__":
    unittest.main()
