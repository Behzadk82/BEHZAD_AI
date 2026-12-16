import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.data.service import DataService
from scripts.db02_enrich_instrument_identity import run


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database" / "schema"


class FakeIdentityProvider:
    def instrument_info(self, instrument_id):
        return {
            "insCode": instrument_id,
            "lVal18AFC": "نمادآزمایی",
            "lVal30": "شرکت آزمایشی",
            "instrumentType": "stock",
            "status": "active",
        }

    def instrument_identity(self, instrument_id):
        return {
            "insCode": instrument_id,
            "cIsin": "IR1234567890",
            "sector": {"cSecVal": "01", "lSecVal": "آزمایشی"},
            "subSector": {"cSoSecVal": 101, "lSoSecVal": "زیر‌بخش آزمایشی"},
        }


class UnknownStatusProvider(FakeIdentityProvider):
    def instrument_info(self, instrument_id):
        row = super().instrument_info(instrument_id)
        row["status"] = "unknown"
        return row


class DB02IdentityEnrichmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.temp.name) / "central.sqlite3")
        self.db.initialize(MIGRATIONS)
        self.service = DataService(db=self.db)
        self.service.register_default_sources()
        self.service._upsert_instrument(
            {"insCode": "INS-1", "lVal18AFC": "نمادآزمایی", "lVal30": "شرکت آزمایشی"},
            "tsetmc_cdn_unofficial",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_dry_run_fetches_identity_and_info_without_mutating_database(self):
        before = self.db.execute(
            "SELECT isin,instrument_type,status FROM instruments WHERE instrument_id='INS-1'"
        )[0]
        result = run(
            self.db, self.service, FakeIdentityProvider(),
            limit=10, delay_seconds=0, apply=False,
        )
        after = self.db.execute(
            "SELECT isin,instrument_type,status FROM instruments WHERE instrument_id='INS-1'"
        )[0]
        self.assertEqual(result["mode"], "dry_run")
        self.assertEqual(result["counts"]["fetched"], 1)
        self.assertEqual(result["counts"]["identity_fetched"], 1)
        self.assertEqual(result["counts"]["isin_filled"], 1)
        self.assertEqual(dict(before), dict(after))

    def test_apply_persists_source_backed_identity_fields(self):
        result = run(
            self.db, self.service, FakeIdentityProvider(),
            limit=10, delay_seconds=0, apply=True,
        )
        row = self.db.execute(
            "SELECT isin,instrument_type,status FROM instruments WHERE instrument_id='INS-1'"
        )[0]
        self.assertEqual(result["counts"]["persisted"], 1)
        self.assertEqual(row["isin"], "IR1234567890")
        self.assertEqual(row["instrument_type"], "stock")
        self.assertEqual(row["status"], "active")
        self.assertFalse(result["synthetic_data_used"])

    def test_unknown_status_is_never_counted_as_filled(self):
        result = run(
            self.db, self.service, UnknownStatusProvider(),
            limit=10, delay_seconds=0, apply=False,
        )
        self.assertEqual(result["counts"]["status_filled"], 0)


if __name__ == "__main__":
    unittest.main()
