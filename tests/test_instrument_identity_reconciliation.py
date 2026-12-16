import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.core.instrument_identity import IdentityError, InstrumentIdentityService
from src.data.service import DataService


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database" / "schema"


class InstrumentIdentityReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db_path = self.root / "behzad.sqlite3"
        self.backup_dir = self.root / "backups"
        self.db = Database(self.db_path)
        self.db.initialize(MIGRATIONS)
        self.data = DataService(db=self.db)
        self.data.register_default_sources()
        self.identity = InstrumentIdentityService(self.db_path)

        self.data._upsert_instrument({
            "insCode": "INS-A", "lva": "AAA", "lvc": "Company A",
            "instrumentID": "IR-SHARED",
        }, "tsetmc_cdn_unofficial")
        self.data._upsert_instrument({
            "insCode": "INS-B", "lva": "BBB", "lvc": "Company B",
            "instrumentID": "IR-UNIQUE-B",
        }, "tsetmc_cdn_unofficial")
        self.data._upsert_instrument({
            "insCode": "INS-C", "lva": "AAA", "lvc": "Company C",
            "instrumentID": "IR-SHARED",
        }, "tsetmc_cdn_unofficial")
        with self.db.connect() as conn:
            conn.execute(
                """INSERT INTO data_sources
                   (source_id, display_name, source_type, base_url, trust_level,
                    enabled, notes, created_at, updated_at)
                   VALUES ('other_source', 'Other source', 'market_data',
                           'https://other.example.invalid', 'unofficial',
                           1, '', '2026-01-01', '2026-01-01')"""
            )
        self.data._upsert_instrument({
            "insCode": "INS-OTHER", "lva": "OTHER", "lvc": "Other source instrument",
        }, "other_source")

        self.identity.register_instrument(
            "INS-A", canonical_symbol="AAA", canonical_name="Verified Company A",
            identity_status="verified", evidence={"source": "official-test-fixture"},
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_dry_run_is_read_only_and_ambiguous_symbols_are_not_aliased(self):
        before = {
            "registry": self.db.execute(
                "SELECT COUNT(*) AS n FROM instrument_identity_registry"
            )[0]["n"],
            "aliases": self.db.execute(
                "SELECT COUNT(*) AS n FROM instrument_identity_aliases"
            )[0]["n"],
        }
        result = self.identity.reconcile_from_instruments()
        after = {
            "registry": self.db.execute(
                "SELECT COUNT(*) AS n FROM instrument_identity_registry"
            )[0]["n"],
            "aliases": self.db.execute(
                "SELECT COUNT(*) AS n FROM instrument_identity_aliases"
            )[0]["n"],
        }
        self.assertEqual(result["status"], "DRY_RUN")
        self.assertEqual(result["records_scanned"], 4)
        self.assertEqual(result["eligible_tsetmc_records"], 3)
        self.assertEqual(result["skipped_other_source_records"], 1)
        self.assertEqual(result["new_registry_rows"], 2)
        self.assertEqual(result["planned_tsetmc_aliases"], 5)
        self.assertEqual(len(result["ambiguous_isins"]), 1)
        self.assertEqual(result["ambiguous_isins"][0]["isin"], "IR-SHARED")
        self.assertEqual(result["ambiguous_symbol_values"], 1)
        self.assertEqual(before, after)

    def test_existing_alias_for_newly_ambiguous_symbol_is_reported_not_deleted(self):
        self.identity.add_instrument_alias(
            "INS-A", "tsetmc_symbol", "AAA",
            evidence={"source": "prior-verified-mapping"},
        )
        result = self.identity.reconcile_from_instruments()
        self.assertEqual(len(result["ambiguous_existing_symbol_aliases"]), 1)
        ambiguity = result["ambiguous_existing_symbol_aliases"][0]
        self.assertEqual(ambiguity["symbol"], "AAA")
        self.assertEqual(ambiguity["existing_instrument_id"], "INS-A")
        self.assertEqual(
            ambiguity["candidate_instrument_ids"], ["INS-A", "INS-C"]
        )
        resolved = self.identity.resolve_instrument("tsetmc_symbol", "AAA")
        self.assertEqual(resolved["status"], "ambiguous")
        self.assertIsNone(resolved["instrument_id"])
        self.assertEqual(resolved["candidates"], ["INS-A", "INS-C"])

    def test_existing_isin_alias_becomes_ambiguous_when_source_is_ambiguous(self):
        self.identity.add_instrument_alias(
            "INS-A", "tsetmc_isin", "IR-SHARED",
            evidence={"source": "prior-verified-mapping"},
        )
        resolved = self.identity.resolve_instrument("tsetmc_isin", "IR-SHARED")
        self.assertEqual(resolved["status"], "ambiguous")
        self.assertIsNone(resolved["instrument_id"])
        self.assertEqual(resolved["candidates"], ["INS-A", "INS-C"])

    def test_company_cisin_alias_cannot_resolve_as_instrument_isin(self):
        self.identity.add_instrument_alias(
            "INS-A", "tsetmc_isin", "IR-COMPANY-ONLY",
            evidence={"source_field": "cIsin"},
        )
        resolved = self.identity.resolve_instrument(
            "tsetmc_isin", "IR-COMPANY-ONLY"
        )
        self.assertEqual(resolved["status"], "unresolved")
        self.assertIsNone(resolved["instrument_id"])

    def test_stale_isin_alias_cannot_override_current_source_identity(self):
        self.identity.add_instrument_alias(
            "INS-A", "tsetmc_isin", "IR-UNIQUE-B",
            evidence={"source": "stale-mapping"},
        )
        resolved = self.identity.resolve_instrument("tsetmc_isin", "IR-UNIQUE-B")
        self.assertEqual(resolved["status"], "unresolved")
        self.assertIsNone(resolved["instrument_id"])
        self.assertEqual(resolved["candidates"], ["INS-B"])

    def test_reconciliation_does_not_erase_provisional_identity_with_blank_source_fields(self):
        self.identity.register_instrument(
            "INS-B", instrument_type="common_stock",
            canonical_symbol="BBB", canonical_name="Company B",
            identity_status="provisional",
            evidence={"source": "previous-nonblank-source"},
        )
        with self.db.connect() as conn, conn:
            conn.execute(
                "UPDATE instruments SET symbol='', name='', instrument_type='' "
                "WHERE instrument_id='INS-B'"
            )
        result = self.identity.reconcile_from_instruments(
            apply=True, backup_dir=self.backup_dir
        )
        self.assertEqual(result["status"], "APPLIED")
        preserved = self.identity.get_instrument("INS-B")
        self.assertEqual(preserved["canonical_symbol"], "BBB")
        self.assertEqual(preserved["canonical_name"], "Company B")
        self.assertEqual(preserved["instrument_type"], "common_stock")

    def test_apply_requires_backup_and_is_idempotent(self):
        with self.assertRaises(IdentityError):
            self.identity.reconcile_from_instruments(apply=True)
        result = self.identity.reconcile_from_instruments(
            apply=True, backup_dir=self.backup_dir
        )
        self.assertEqual(result["status"], "APPLIED")
        self.assertEqual(result["new_registry_rows"], 2)
        self.assertEqual(result["eligible_tsetmc_records"], 3)
        self.assertEqual(result["skipped_other_source_records"], 1)
        self.assertEqual(result["applied_tsetmc_aliases"], 5)
        self.assertEqual(
            self.identity.resolve_instrument("tsetmc_isin", "IR-UNIQUE-B")["instrument_id"],
            "INS-B",
        )
        ambiguous_isin = self.identity.resolve_instrument("tsetmc_isin", "IR-SHARED")
        self.assertEqual(ambiguous_isin["status"], "ambiguous")
        self.assertIsNone(ambiguous_isin["instrument_id"])
        self.assertEqual(ambiguous_isin["candidates"], ["INS-A", "INS-C"])
        self.assertIsNone(self.identity.get_instrument("INS-OTHER"))
        self.assertTrue(Path(result["backup_path"]).is_file())

        verified = self.identity.get_instrument("INS-A")
        self.assertEqual(verified["identity_status"], "verified")
        self.assertEqual(verified["canonical_name"], "Verified Company A")
        ambiguous = self.identity.resolve_instrument("tsetmc_symbol", "AAA")
        self.assertEqual(ambiguous["status"], "ambiguous")
        self.assertIsNone(ambiguous["instrument_id"])
        self.assertEqual(ambiguous["candidates"], ["INS-A", "INS-C"])
        self.assertEqual(
            self.identity.resolve_instrument("tsetmc_symbol", "BBB")["instrument_id"],
            "INS-B",
        )
        self.assertEqual(
            self.db.execute("SELECT COUNT(*) AS n FROM instrument_company_links")[0]["n"],
            0,
        )

        repeated = self.identity.reconcile_from_instruments()
        self.assertEqual(repeated["new_registry_rows"], 0)
        self.assertEqual(repeated["planned_tsetmc_aliases"], 0)


    def test_identity_coverage_is_read_only_and_exposes_missing_source_fields(self):
        from scripts.db02_identity_coverage import identity_coverage

        before = self.db.execute(
            "SELECT COUNT(*) AS n FROM instrument_identity_registry"
        )[0]["n"]
        result = identity_coverage(self.db)
        after = self.db.execute(
            "SELECT COUNT(*) AS n FROM instrument_identity_registry"
        )[0]["n"]
        self.assertEqual(result["target_instruments"], 3)
        self.assertEqual(result["missing_isin"], 0)
        self.assertEqual(result["missing_instrument_type"], 3)
        self.assertEqual(result["registry_rows"], 1)
        self.assertEqual(result["read_only"], True)
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
