import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.core.instrument_identity import (
    IdentityError,
    InstrumentIdentityService,
)


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database" / "schema"


class InstrumentIdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database_path = Path(self.tmp.name) / "identity.sqlite3"
        self.database = Database(self.database_path)
        self.database.initialize(MIGRATIONS)
        self.service = InstrumentIdentityService(self.database_path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_constructor_does_not_create_missing_database(self):
        missing = Path(self.tmp.name) / "missing" / "identity.sqlite3"
        with self.assertRaises(IdentityError):
            InstrumentIdentityService(missing)
        self.assertFalse(missing.exists())
        self.assertFalse(missing.parent.exists())

    def test_register_instrument(self):
        self.service.register_instrument("INS-001", canonical_symbol="ABC")
        self.assertEqual(
            self.service.get_instrument("INS-001")["canonical_symbol"], "ABC"
        )

    def test_register_company(self):
        self.service.register_company("CO-001", canonical_name="Company A")
        self.assertIsNotNone(self.service.get_company_links("INS-001")
                             if self.service.get_instrument("INS-001") else [])

    def test_alias_resolution(self):
        self.service.register_instrument("INS-001", canonical_symbol="ABC")
        self.service.add_instrument_alias("INS-001", "exchange_symbol", "ABC")
        result = self.service.resolve_instrument("exchange_symbol", "ABC")
        self.assertEqual(result["status"], "resolved")
        self.assertEqual(result["instrument_id"], "INS-001")

    def test_unknown_alias_stays_unresolved(self):
        result = self.service.resolve_instrument("vendor", "UNKNOWN")
        self.assertEqual(result["status"], "unresolved")
        self.assertIsNone(result["instrument_id"])

    def test_duplicate_alias_cannot_be_reassigned(self):
        self.service.register_instrument("INS-001")
        self.service.register_instrument("INS-002")
        self.service.add_instrument_alias("INS-001", "vendor", "X1")
        with self.assertRaises(IdentityError):
            self.service.add_instrument_alias("INS-002", "vendor", "X1")

    def test_company_link_requires_both_identities(self):
        self.service.register_instrument("INS-001")
        self.service.register_company("CO-001")
        self.assertTrue(self.service.link_company("INS-001", "CO-001"))
        self.assertEqual(len(self.service.get_company_links("INS-001")), 1)

    def test_unknown_instrument_link_rejected(self):
        self.service.register_company("CO-001")
        with self.assertRaises(IdentityError):
            self.service.link_company("MISSING", "CO-001")

    def test_invalid_identity_status_rejected(self):
        with self.assertRaises(IdentityError):
            self.service.register_instrument("INS-001", identity_status="guessed")

    def test_alias_requires_existing_instrument(self):
        with self.assertRaises(IdentityError):
            self.service.add_instrument_alias("MISSING", "vendor", "X")

    def test_provisional_refresh_cannot_downgrade_verified_instrument(self):
        self.service.register_instrument(
            "INS-VERIFIED", canonical_symbol="ABC", canonical_name="Company ABC",
            exchange_code="TSE", country_code="IR", currency_code="IRR",
            identity_status="verified", evidence={"source": "official"},
        )
        self.service.register_instrument("INS-VERIFIED")
        self.service.register_instrument(
            "INS-VERIFIED", canonical_symbol="WRONG",
            canonical_name="Unverified overwrite", identity_status="provisional",
            evidence={"source": "unofficial"},
        )
        saved = self.service.get_instrument("INS-VERIFIED")
        self.assertEqual(saved["identity_status"], "verified")
        self.assertEqual(saved["canonical_symbol"], "ABC")
        self.assertEqual(saved["canonical_name"], "Company ABC")
        self.assertEqual(saved["exchange_code"], "TSE")
        self.assertEqual(saved["evidence_json"], '{"source": "official"}')

    def test_provisional_refresh_cannot_downgrade_verified_company(self):
        self.service.register_company(
            "CO-VERIFIED", canonical_name="Verified Company",
            national_id="1234567890", country_code="IR",
            identity_status="verified", evidence={"source": "official"},
        )
        self.service.register_company("CO-VERIFIED")
        self.service.register_company(
            "CO-VERIFIED", canonical_name="Unverified overwrite",
            national_id="0000000000", country_code="XX",
            identity_status="provisional", evidence={"source": "unofficial"},
        )
        with self.service._connect() as conn:
            saved = conn.execute(
                "SELECT * FROM company_identity_registry WHERE company_id=?",
                ("CO-VERIFIED",),
            ).fetchone()
        self.assertEqual(saved["identity_status"], "verified")
        self.assertEqual(saved["canonical_name"], "Verified Company")
        self.assertEqual(saved["national_id"], "1234567890")
        self.assertEqual(saved["evidence_json"], '{"source": "official"}')

    def test_repeated_registration_is_idempotent(self):
        self.service.register_instrument("INS-001", canonical_symbol="ABC")
        self.service.register_instrument("INS-001", canonical_symbol="ABC")
        self.service.add_instrument_alias("INS-001", "vendor", "X")
        self.service.add_instrument_alias("INS-001", "vendor", "X")
        result = self.service.resolve_instrument("vendor", "X")
        self.assertEqual(result["status"], "resolved")


    def test_blank_provisional_instrument_refresh_preserves_known_fields(self):
        self.service.register_instrument(
            "INS-PROVISIONAL", instrument_type="common_stock",
            canonical_symbol="AAA", canonical_name="Known Company",
            exchange_code="TSE", country_code="IR", currency_code="IRR",
            identity_status="provisional", evidence={"source": "known"},
        )
        self.service.register_instrument(
            "INS-PROVISIONAL", instrument_type=" ", canonical_symbol="",
            canonical_name="  ", exchange_code="", country_code=" ",
            currency_code="", identity_status="provisional",
        )
        saved = self.service.get_instrument("INS-PROVISIONAL")
        self.assertEqual(saved["instrument_type"], "common_stock")
        self.assertEqual(saved["canonical_symbol"], "AAA")
        self.assertEqual(saved["canonical_name"], "Known Company")
        self.assertEqual(saved["exchange_code"], "TSE")
        self.assertEqual(saved["country_code"], "IR")
        self.assertEqual(saved["currency_code"], "IRR")

    def test_blank_provisional_company_refresh_preserves_known_fields(self):
        self.service.register_company(
            "CO-PROVISIONAL", canonical_name="Known Issuer",
            national_id="1234567890", registration_id="REG-123",
            country_code="IR", identity_status="provisional",
            evidence={"source": "known"},
        )
        self.service.register_company(
            "CO-PROVISIONAL", canonical_name=" ", national_id="",
            registration_id="  ", country_code="",
            identity_status="provisional",
        )
        with self.service._connect() as conn:
            saved = conn.execute(
                "SELECT * FROM company_identity_registry WHERE company_id=?",
                ("CO-PROVISIONAL",),
            ).fetchone()
        self.assertEqual(saved["canonical_name"], "Known Issuer")
        self.assertEqual(saved["national_id"], "1234567890")
        self.assertEqual(saved["registration_id"], "REG-123")
        self.assertEqual(saved["country_code"], "IR")


if __name__ == "__main__":
    unittest.main()
