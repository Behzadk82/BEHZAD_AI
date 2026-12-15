import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.data.service import DataService
from src.core.instrument_identity import InstrumentIdentityService


class _Tsetmc:
    SOURCE_ID = "tsetmc_cdn_unofficial"
    def market_watch(self):
        return [{"insCode": "INS-100", "lVal18AFC": "نمادآزمایی", "lVal30": "شرکت آزمایشی"}]


class _Codal:
    SOURCE_ID = "codal_search_unofficial"


class CodalIdentityLinkageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = Database(self.root / "central.sqlite3")
        self.svc = DataService(self.db, _Tsetmc(), _Codal())
        self.svc.initialize()
        self.svc.register_default_sources()

    def tearDown(self):
        self.tmp.cleanup()

    def test_exact_codal_company_and_known_instrument_are_linked_provisionally(self):
        self.svc.collect_market_watch()
        doc = {
            "title": "صورت مالی",
            "insCode": "INS-100",
            "CompanyCode": "CODAL-COMP-9",
            "Symbol": "نمادآزمایی",
            "LetterUrl": "https://www.codal.ir/Reports/LetterView.aspx?LetterId=9",
        }
        result = self.svc.store_documents("codal_search_unofficial", [doc], "financial_report")
        self.assertEqual(result["saved"], 1)
        row = self.db.execute("SELECT instrument_id, company_id, identity_resolution_status FROM company_documents")[0]
        self.assertEqual(row["instrument_id"], "INS-100")
        self.assertEqual(row["company_id"], "CODAL:CODAL-COMP-9")
        self.assertEqual(row["identity_resolution_status"], "provisional")
        identity = InstrumentIdentityService(self.db.path)
        self.assertEqual(len(identity.get_company_links("INS-100")), 1)
        company = self.db.execute("SELECT identity_status FROM company_identity_registry WHERE company_id=?", ("CODAL:CODAL-COMP-9",))[0]
        self.assertEqual(company["identity_status"], "provisional")

    def test_unknown_instrument_is_not_attached_even_when_symbol_matches(self):
        self.svc.collect_market_watch()
        doc = {"title": "گزارش", "insCode": "UNKNOWN-INS", "CompanyCode": "CODAL-COMP-10", "Symbol": "نمادآزمایی"}
        self.svc.store_documents("codal_search_unofficial", [doc], "financial_report")
        row = self.db.execute("SELECT instrument_id, company_id, identity_resolution_status FROM company_documents")[0]
        self.assertIsNone(row["instrument_id"])
        self.assertEqual(row["company_id"], "CODAL:CODAL-COMP-10")
        self.assertEqual(row["identity_resolution_status"], "provisional")

    def test_symbol_only_document_remains_unresolved(self):
        doc = {"title": "گزارش", "Symbol": "نمادآزمایی"}
        self.svc.store_documents("codal_search_unofficial", [doc], "financial_report")
        row = self.db.execute("SELECT instrument_id, company_id, identity_resolution_status FROM company_documents")[0]
        self.assertIsNone(row["instrument_id"])
        self.assertIsNone(row["company_id"])
        self.assertEqual(row["identity_resolution_status"], "unresolved")

    def test_company_code_without_instrument_is_preserved(self):
        doc = {"title": "گزارش", "CompanyCode": "CODAL-COMP-11"}
        self.svc.store_documents("codal_search_unofficial", [doc], "financial_report")
        row = self.db.execute("SELECT company_id, instrument_id FROM company_documents")[0]
        self.assertEqual(row["company_id"], "CODAL:CODAL-COMP-11")
        self.assertIsNone(row["instrument_id"])

    def test_non_codal_documents_do_not_receive_codal_identity(self):
        doc = {"title": "خبر", "CompanyCode": "CODAL-COMP-12", "insCode": "INS-100"}
        self.svc.store_documents("tsetmc_cdn_unofficial", [doc], "company_news")
        row = self.db.execute("SELECT company_id, instrument_id, identity_resolution_status FROM company_documents")[0]
        self.assertIsNone(row["company_id"])
        self.assertIsNone(row["instrument_id"])
        self.assertEqual(row["identity_resolution_status"], "unresolved")

    def test_backfill_links_existing_raw_codal_document_using_exact_ids(self):
        import json
        import hashlib
        self.svc.collect_market_watch()
        raw = {"title": "گزارش قدیمی", "CompanyCode": "CODAL-COMP-13", "insCode": "INS-100", "Symbol": "نمادآزمایی"}
        raw_json = json.dumps(raw, ensure_ascii=False)
        content_hash = hashlib.sha256(raw_json.encode("utf-8")).hexdigest()
        with self.db.connect() as conn, conn:
            conn.execute(
                "INSERT INTO company_documents(document_id,instrument_id,symbol,document_type,title,source_id,fetched_at,raw_json,content_hash) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                ("OLD-CODAL-DOC", None, "نمادآزمایی", "financial_report", "گزارش قدیمی", "codal_search_unofficial", "2026-12-11T00:00:00+00:00", raw_json, content_hash),
            )
        result = self.svc.backfill_codal_document_identities()
        self.assertEqual(result["scanned"], 1)
        row = self.db.execute("SELECT instrument_id, company_id, identity_resolution_status FROM company_documents WHERE document_id='OLD-CODAL-DOC'")[0]
        self.assertEqual(row["instrument_id"], "INS-100")
        self.assertEqual(row["company_id"], "CODAL:CODAL-COMP-13")
        self.assertEqual(row["identity_resolution_status"], "provisional")


if __name__ == "__main__":
    unittest.main()
