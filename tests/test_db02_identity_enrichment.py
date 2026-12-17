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
            "lSoc30": "شرکت مادر آزمایشی",
            "instrumentID": "IR0987654321",
            "instrumentType": "stock",
            "status": "active",
        }

    def instrument_identity(self, instrument_id):
        return {
            "insCode": instrument_id,
            "instrumentID": "IR0987654321",
            "cIsin": "IR1234567890",
            "lVal18AFC": "نمادآزمایی",
            "lVal30": "شرکت آزمایشی",
            "sector": {"cSecVal": "01", "lSecVal": "آزمایشی"},
            "subSector": {"cSoSecVal": 101, "lSoSecVal": "زیر‌بخش آزمایشی"},
        }

    def static_data(self):
        return [{"type": "YVal", "code": 311, "name": "نوع ابزار از مرجع TSETMC"}]

    def instrument_state(self, instrument_id, date):
        return {
            "instrumentState": [{
                "insCode": instrument_id,
                "dEven": int(date),
                "cEtaval": "A",
                "cEtavalTitle": "مجاز",
            }]
        }


class YValOnlyProvider(FakeIdentityProvider):
    def instrument_info(self, instrument_id):
        return {
            "insCode": instrument_id,
            "lVal18AFC": "نمادآزمایی",
            "lVal30": "شرکت آزمایشی",
            "yVal": "311",
        }


class UnknownStatusProvider(FakeIdentityProvider):
    def instrument_info(self, instrument_id):
        row = super().instrument_info(instrument_id)
        row["status"] = "unknown"
        return row

    def instrument_state(self, instrument_id, date):
        return {"instrumentState": []}


class EmptyIdentityEndpointProvider(FakeIdentityProvider):
    def instrument_identity(self, instrument_id):
        return {
            "insCode": "0",
            "cIsin": "IR1234567890",
        }


class QuoteStateFallbackProvider(FakeIdentityProvider):
    def instrument_state(self, instrument_id, date):
        return {"instrumentState": []}

    def quote(self, instrument_id):
        return {
            "insCode": instrument_id,
            "instrumentState": {
                "cEtaval": "A",
                "cEtavalTitle": "مجاز",
            },
        }


class ZeroSentinelCorroboratedIdentityProvider(FakeIdentityProvider):
    def instrument_info(self, instrument_id):
        row = super().instrument_info(instrument_id)
        row["cIsin"] = "IR1234567890"
        return row

    def instrument_identity(self, instrument_id):
        row = super().instrument_identity(instrument_id)
        row["insCode"] = "0"
        return row


class ZeroSentinelQuotePlaceholderProvider(FakeIdentityProvider):
    def instrument_info(self, instrument_id):
        row = super().instrument_info(instrument_id)
        row["status"] = "unknown"
        return row

    def instrument_state(self, instrument_id, date):
        return {"instrumentState": []}

    def quote(self, instrument_id):
        return {
            "insCode": "0",
            "instrumentState": {
                "insCode": None,
                "cEtaval": "A",
                "cEtavalTitle": "مجاز",
            },
        }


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
        self.assertEqual(row["isin"], "IR0987654321")
        self.assertEqual(result["counts"]["registry_instruments"], 1)
        self.assertEqual(result["counts"]["company_rows_registered"], 1)
        self.assertEqual(result["counts"]["company_links_registered"], 1)
        company = self.db.execute(
            "SELECT company_id,canonical_name FROM company_identity_registry"
        )[0]
        self.assertEqual(company["company_id"], "IR1234567890")
        self.assertEqual(company["canonical_name"], "شرکت مادر آزمایشی")
        link = self.db.execute("SELECT company_id FROM instrument_company_links")[0]
        self.assertEqual(link["company_id"], "IR1234567890")
        self.assertEqual(result["coverage_after"]["registry_rows"], 1)
        self.assertEqual(result["coverage_after"]["company_rows"], 1)
        self.assertEqual(
            result["acceptance"],
            "SOURCE_ENRICHMENT_COMPLETE_PENDING_INDEPENDENT_VERIFICATION",
        )
        self.assertEqual(row["instrument_type"], "stock")
        self.assertEqual(row["status"], "مجاز")
        self.assertEqual(result["counts"]["state_fetched"], 1)
        self.assertFalse(result["synthetic_data_used"])
        repeated = run(
            self.db, self.service, FakeIdentityProvider(),
            limit=10, delay_seconds=0, apply=True,
        )
        self.assertEqual(repeated["counts"]["targeted"], 0)

    def test_zero_identity_endpoint_response_does_not_discard_valid_info(self):
        result = run(
            self.db, self.service, EmptyIdentityEndpointProvider(),
            limit=10, delay_seconds=0, apply=False,
        )
        self.assertEqual(result["counts"]["info_fetched"], 1)
        self.assertEqual(result["counts"]["identity_fetched"], 0)
        self.assertEqual(result["counts"]["fetched"], 1)
        self.assertEqual(result["counts"]["errors"], 0)
        self.assertTrue(any(
            warning.get("endpoint") == "GetInstrumentIdentity"
            for item in result["failures"]
            for warning in item.get("endpoint_warnings", [])
        ))

    def test_zero_sentinel_identity_is_accepted_only_when_correlated_with_info(self):
        result = run(
            self.db, self.service, ZeroSentinelCorroboratedIdentityProvider(),
            limit=10, delay_seconds=0, apply=False,
        )
        self.assertEqual(result["counts"]["identity_fetched"], 1)
        self.assertEqual(result["counts"]["fetched"], 1)
        self.assertEqual(result["counts"]["errors"], 0)

    def test_zero_sentinel_quote_placeholder_is_not_assigned_to_instrument(self):
        result = run(
            self.db, self.service, ZeroSentinelQuotePlaceholderProvider(),
            limit=10, delay_seconds=0, apply=False,
        )
        self.assertEqual(result["counts"]["state_fetched"], 0)
        self.assertEqual(result["counts"]["status_filled"], 0)

    def test_quote_embedded_state_is_used_when_date_state_is_empty(self):
        result = run(
            self.db, self.service, QuoteStateFallbackProvider(),
            limit=10, delay_seconds=0, apply=False,
        )
        self.assertEqual(result["counts"]["state_fetched"], 1)
        self.assertEqual(result["counts"]["status_filled"], 1)

    def test_unknown_status_is_never_counted_as_filled(self):
        result = run(
            self.db, self.service, UnknownStatusProvider(),
            limit=10, delay_seconds=0, apply=False,
        )
        self.assertEqual(result["counts"]["status_filled"], 0)

    def test_yval_is_normalized_only_through_source_reference_dictionary(self):
        result = run(
            self.db, self.service, YValOnlyProvider(),
            limit=10, delay_seconds=0, apply=True,
        )
        row = self.db.execute(
            "SELECT instrument_type FROM instruments WHERE instrument_id='INS-1'"
        )[0]
        self.assertEqual(row["instrument_type"], "نوع ابزار از مرجع TSETMC")
        self.assertEqual(result["counts"]["instrument_type_filled"], 1)
        self.assertEqual(result["counts"]["type_dictionary_entries"], 1)

    def test_confirmed_common_stock_yval_is_normalized_without_dictionary_guessing(self):
        class CommonStockProvider(FakeIdentityProvider):
            def instrument_info(self, instrument_id):
                return {
                    "insCode": instrument_id,
                    "lVal18AFC": "نمادآزمایی",
                    "lVal30": "شرکت آزمایشی",
                    "yVal": "300",
                }

            def static_data(self):
                return []

        result = run(
            self.db, self.service, CommonStockProvider(),
            limit=10, delay_seconds=0, apply=True,
        )
        row = self.db.execute(
            "SELECT instrument_type FROM instruments WHERE instrument_id='INS-1'"
        )[0]
        self.assertEqual(row["instrument_type"], "سهام")
        self.assertEqual(result["counts"]["instrument_type_filled"], 1)

    def test_unknown_yval_is_not_guessed(self):
        class UnmappedProvider(YValOnlyProvider):
            def static_data(self):
                return [{"type": "YVal", "code": 999, "name": "نوع دیگر"}]

        result = run(
            self.db, self.service, UnmappedProvider(),
            limit=10, delay_seconds=0, apply=False,
        )
        self.assertEqual(result["counts"]["instrument_type_filled"], 0)
        self.assertEqual(result["counts"]["type_code_unmapped"], 1)


if __name__ == "__main__":
    unittest.main()
