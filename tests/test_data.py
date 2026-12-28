from __future__ import annotations
import hashlib, json, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
from src.core.database import Database
from src.data.service import DataService
from scripts.db02_db05_operational_sync import (
    collect_history_coverage, history_data_quality_acceptance,
    select_history_candidates, start_history_checkpoint, finish_history_checkpoint,
)

class FakeTsetmc:
    SOURCE_ID="tsetmc_cdn_unofficial"
    def market_watch(self):
        return [{"insCode":"1001","lVal18AFC":"نمادآزمایی","lVal30":"شرکت آزمایشی","flowTitle":"بورس"}]
    def search_instruments(self,q): return [{"insCode":"1002","lVal18AFC":"جستجو","lVal30":"شرکت جستجو"}]
    def instrument_info(self,c): return {"insCode":c,"lVal18AFC":"نمادآزمایی","lVal30":"شرکت آزمایشی","instrumentID":"IR1234567890","cIsin":"IRCOMPANY123456","flowTitle":"بورس","instrumentType":"stock","status":"active","active":True,"zTitad":1000,"floatShares":250}
    def quote(self,c): return {"insCode":c,"pClosing":1234,"qTotTran5J":100,"qTotCap":123400}
    def daily_history(self,c,top): return [{"dEven":14050101,"pClosing":1200,"last":1180,"pDrCotVal":1185}]
    def client_type(self,c): return {"buy_I_Volume":10,"buy_N_Volume":20}
    def shareholders(self,c): return [{"shareholder":"مالک نمونه","shares":100}]

class FakeCodal:
    SOURCE_ID = "codal_search_unofficial"

    def search(self, params):
        return {"Letters": [{
            "Title": "صورت مالی سالانه",
            "Symbol": "نمادآزمایی",
            "CompanyCode": "C-100",
            "TracingNo": "L-100",
            "LetterUrl": "https://www.codal.ir/Reports/LetterView.aspx?LetterId=100",
        }]}

    def fetch_document_html(self, url):
        return {
            "url": url,
            "html": "<h2>صورت وضعیت مالی</h2><table><tr><th>شرح</th><th>۱۴۰۴</th></tr><tr><td>دارایی</td><td>۱۰۰۰</td></tr></table>",
            "encoding": "utf-8",
            "http_status": 200,
        }

class DataTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.db=Database(self.root/"central.sqlite3")
        self.svc=DataService(self.db,FakeTsetmc(),FakeCodal())
        self.svc.initialize(); self.svc.register_default_sources()
    def tearDown(self): self.tmp.cleanup()
    def test_upsert_rejects_boolean_instrument_identity(self):
        before = self.db.execute(
            "SELECT COUNT(*) AS n FROM instruments"
        )[0]["n"]
        accepted, reason = self.svc._upsert_instrument(
            {"insCode": True, "lVal18AFC": "نماد نامعتبر"},
            FakeTsetmc.SOURCE_ID,
        )
        after = self.db.execute(
            "SELECT COUNT(*) AS n FROM instruments"
        )[0]["n"]
        self.assertFalse(accepted)
        self.assertEqual(reason, "invalid_identity_type")
        self.assertEqual(before, after)

    def test_migration_adds_tables_to_same_database(self):
        names={r["name"] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertTrue({"data_sources","instruments","market_observations","company_documents","ingestion_runs","data_quality_issues","market_history_records"}.issubset(names))
        self.assertEqual(self.db.health_check()["migration_count"], len(list((Path(__file__).resolve().parents[1]/"database"/"schema").glob("*.sql"))))
    def test_market_watch_persists_instrument(self):
        result=self.svc.collect_market_watch(); self.assertEqual(result["saved"],1)
        self.assertEqual(self.db.execute("SELECT symbol FROM instruments")[0]["symbol"],"نمادآزمایی")
    def test_partial_instrument_refresh_preserves_known_identity_attributes(self):
        self.svc._upsert_instrument({
            "insCode": "PRESERVE-1",
            "lVal18AFC": "نمادحفظ",
            "lVal30": "شرکت حفظ",
            "instrumentID": "IR1234567890",
            "cIsin": "IRCOMPANY123456",
            "flowTitle": "بورس",
            "instrumentType": "stock",
            "status": "active",
            "active": True,
        }, "tsetmc_cdn_unofficial")
        self.svc._upsert_instrument({
            "insCode": "PRESERVE-1",
            "lVal18AFC": "نمادحفظ",
            "lVal30": "",
        }, "tsetmc_cdn_unofficial")
        row = self.db.execute(
            "SELECT name,isin,market,instrument_type,status,active FROM instruments "
            "WHERE instrument_id='PRESERVE-1'"
        )[0]
        self.assertEqual(row["name"], "شرکت حفظ")
        self.assertEqual(row["isin"], "IR1234567890")
        self.assertEqual(row["market"], "بورس")
        self.assertEqual(row["instrument_type"], "stock")
        self.assertEqual(row["status"], "active")
        self.assertEqual(row["active"], 1)

    def test_market_watch_persists_raw_and_conservative_normalization(self):
        result = self.svc.collect_market_watch()
        self.assertEqual(result["market_data_persistence"]["inserted"], 1)
        rows = self.db.execute(
            "SELECT dataset_type,observation_time,quality_status,normalized_json,unit_metadata_json "
            "FROM market_data_records WHERE dataset_type='market_watch'"
        )
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["observation_time"])
        self.assertEqual(rows[0]["quality_status"], "raw_only")
        normalized = json.loads(rows[0]["normalized_json"])
        self.assertFalse(normalized["units_verified"])
        self.assertFalse(normalized["observation_time_inferred"])

    def test_search_stores_results(self):
        result=self.svc.search_symbols("جستجو"); self.assertEqual(result["saved_to_central_database"],1)
    def test_history_and_duplicate_detection(self):
        self.svc.collect_market_watch()
        first=self.svc.collect_symbol_history("1001"); second=self.svc.collect_symbol_history("1001")
        self.assertGreater(first["saved"],0); self.assertGreater(second["duplicates"],0)
        self.assertEqual(first["daily_history"]["inserted"], 1)
        instrument = self.db.execute(
            "SELECT isin,market,instrument_type,status,active FROM instruments "
            "WHERE instrument_id='1001'"
        )[0]
        self.assertEqual(instrument["isin"], "IR1234567890")
        self.assertEqual(instrument["market"], "بورس")
        self.assertEqual(instrument["instrument_type"], "stock")
        self.assertEqual(instrument["status"], "active")
        self.assertEqual(instrument["active"], 1)
        quote_rows = self.db.execute(
            "SELECT dataset_type,quality_status,normalized_json FROM market_data_records WHERE dataset_type='quote'"
        )
        self.assertEqual(len(quote_rows), 1)
        quote_normalized = json.loads(quote_rows[0]["normalized_json"])
        self.assertEqual(quote_normalized["close_price"], 1234)
        self.assertEqual(quote_normalized["volume"], 100)
        self.assertFalse(quote_normalized["units_verified"])
        self.assertEqual(second["daily_history"]["duplicates"], 1)
        bars = self.db.execute(
            "SELECT source_date_raw, source_calendar, close_price, last_price, normalized_json, "
            "quality_status FROM market_history_records WHERE instrument_id='1001'"
        )
        self.assertEqual(len(bars), 1)
        self.assertEqual(bars[0]["source_date_raw"], "14050101")
        self.assertIsNone(bars[0]["source_calendar"])
        self.assertIsNone(json.loads(bars[0]["normalized_json"])["observation_time"])
        self.assertEqual(bars[0]["close_price"], 1200)
        self.assertEqual(bars[0]["last_price"], 1180)
        self.assertEqual(bars[0]["quality_status"], "incomplete")
        retrieved = self.svc.get_daily_history("1001")
        self.assertEqual(retrieved["count"], 1)
        self.assertEqual(retrieved["records"][0]["normalized"]["last_price"], 1180)
        self.assertFalse(retrieved["calendar_inferred"])
        coverage = collect_history_coverage(self.db, target_instrument_count=1)
        self.assertEqual(coverage["instruments_with_history"], 1)
        self.assertEqual(coverage["instrument_coverage_pct"], 100.0)
        self.assertEqual(coverage["duplicate_instrument_date_groups"], 0)
        self.assertEqual(coverage["invalid_source_date_rows"], 0)
        self.assertEqual(coverage["unknown_unit_rows"], 1)
        self.assertEqual(coverage["unknown_adjustment_rows"], 1)
        self.assertEqual(coverage["incomplete_quality_rows"], 1)
        self.assertEqual(coverage["trading_calendar_gap_analysis"], "AWAITING_VERIFIED_CALENDAR")
        self.assertFalse(history_data_quality_acceptance(coverage))
        with self.assertRaises(ValueError):
            self.svc.get_daily_history("1001", start_date="1405/01/01")
    def test_history_candidates_exclude_instruments_from_other_sources(self):
        with self.db.connect() as conn, conn:
            conn.execute(
                """INSERT INTO data_sources
                   (source_id,display_name,source_type,base_url,trust_level,enabled,notes,created_at,updated_at)
                   VALUES('other_source','Other source','market_data','https://other.invalid',
                          'unofficial',1,'','2026-01-01','2026-01-01')"""
            )
        ok, detail = self.svc._upsert_instrument(
            {"insCode": "OTHER-1", "lVal18AFC": "OTHER", "lVal30": "Other source instrument"},
            "other_source",
        )
        self.assertTrue(ok, detail)
        self.svc.collect_market_watch()
        self.assertEqual(select_history_candidates(self.db), ["1001"])

    def test_full_history_checkpoint_does_not_skip_partial_existing_history(self):
        self.svc.collect_market_watch()
        self.svc._persist_daily_history_records("1001", [
            {"dEven": 14050101, "pClosing": 1200, "last": 1180,
             "priceFirst": 1190, "priceMax": 1210, "priceMin": 1180,
             "qTotTran5J": 100}
        ])
        self.assertEqual(select_history_candidates(self.db), ["1001"])
        start_history_checkpoint(self.db, "1001")
        finish_history_checkpoint(
            self.db, "1001", status="partial", records_received=1,
            records_inserted=1, source_dates=["14050101"], error="incomplete"
        )
        self.assertEqual(select_history_candidates(self.db), ["1001"])
        start_history_checkpoint(self.db, "1001")
        finish_history_checkpoint(
            self.db, "1001", status="completed", records_received=1,
            records_inserted=1, source_dates=["14050101"]
        )
        self.assertEqual(select_history_candidates(self.db), [])
        state = self.db.execute(
            "SELECT status,attempt_count,source_date_min,source_date_max "
            "FROM market_history_ingestion_state WHERE instrument_id='1001'"
        )[0]
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["attempt_count"], 2)
        self.assertEqual(state["source_date_min"], "14050101")
        self.assertEqual(state["source_date_max"], "14050101")

    def test_incomplete_daily_bars_are_counted_and_batch_is_partial(self):
        self.svc.collect_market_watch()
        result = self.svc._persist_daily_history_records("1001", [
            {"dEven": 14050101, "pClosing": 1200, "last": 1180}
        ])
        self.assertEqual(result["inserted"], 1)
        self.assertEqual(result["rejected"], 0)
        self.assertEqual(result["incomplete"], 1)
        self.assertEqual(result["status"], "partial")
        batch = self.db.execute(
            "SELECT status FROM market_data_batches WHERE batch_id=?",
            (result["batch_id"],)
        )[0]
        self.assertEqual(batch["status"], "partial")

    def test_client_type_and_shareholders_are_persisted_with_raw_provenance(self):
        self.svc.collect_market_watch()
        result = self.svc.collect_symbol_history("1001")
        self.assertEqual(result["status"], "partial")  # fixture daily bar is intentionally incomplete
        self.assertEqual(result["participant_persistence"]["client_type"]["saved"], 1)
        self.assertEqual(result["participant_persistence"]["shareholders"]["saved"], 1)
        rows = self.db.execute(
            "SELECT observation_type,payload_json FROM market_observations "
            "WHERE observation_type IN ('client_type','shareholders') "
            "ORDER BY observation_type"
        )
        self.assertEqual(len(rows), 2)
        by_type = {row["observation_type"]: json.loads(row["payload_json"]) for row in rows}
        client = by_type["client_type"]
        self.assertEqual(client["raw"]["buy_I_Volume"], 10)
        self.assertEqual(client["normalized"]["buy_individual_volume"], 10)
        self.assertEqual(client["normalized"]["buy_legal_volume"], 20)
        self.assertFalse(client["normalized"]["units_verified"])
        shareholder = by_type["shareholders"]
        self.assertEqual(shareholder["raw"]["shareholder"], "مالک نمونه")
        self.assertEqual(shareholder["normalized"]["quality_status"], "raw_only")
        second = self.svc.collect_symbol_history("1001")
        self.assertEqual(second["participant_persistence"]["client_type"]["duplicates"], 1)
        self.assertEqual(second["participant_persistence"]["shareholders"]["duplicates"], 1)

    def test_empty_participant_feeds_are_not_reported_as_success(self):
        self.svc.collect_market_watch()
        self.svc.tsetmc.client_type = lambda _code: {}
        self.svc.tsetmc.shareholders = lambda _code: []
        result = self.svc.collect_symbol_history("1001")
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["source_outcomes"]["client_type"], "empty_source_response")
        self.assertEqual(result["source_outcomes"]["shareholders"], "empty_source_response")
        self.assertTrue(any(
            item.get("status") == "empty_source_response"
            for item in result["errors"]
        ))

    def test_codal_search_persists_detail_and_attachment_extraction_metadata(self):
        detail = {
            "url": "https://www.codal.ir/Reports/LetterView.aspx?LetterId=100",
            "source": "codal",
            "raw_record": {
                "url": "https://www.codal.ir/Reports/LetterView.aspx?LetterId=100",
                "html": "<table><tr><th>شرح</th><th>۱۴۰۴</th></tr><tr><td>صورت وضعیت مالی</td><td>۱۰۰۰</td></tr></table>",
                "source": "codal",
                "fetch_metadata": {"http_status": 200, "encoding": "utf-8", "content_bytes": 100},
            },
            "fetch_metadata": {"http_status": 200, "encoding": "utf-8", "content_bytes": 100},
            "financial_tables": {"tables": [], "table_count": 0, "source_format": "html",
                                 "values_converted": False, "units_inferred": False,
                                 "periods_inferred": False},
            "financial_metadata": {"explicit_dates": {"dates": [], "date_count": 0},
                                   "line_items": {"items": [], "item_count": 0}},
            "links": [{"url": "https://www.codal.ir/Reports/Attachment/1.pdf", "kind": "link"}],
            "attachment_count": 1,
            "attachment_extractions": [{
                "url": "https://www.codal.ir/Reports/Attachment/1.pdf",
                "format": "pdf", "sha256": "a" * 64,
                "extraction": {"status": "no_text_layer", "format": "pdf"},
                "raw_content_retained": True,
            }],
            "attachment_errors": [],
        }
        with patch("src.data.service.fetch_codal_document_detail", return_value=detail):
            result = self.svc.collect_codal_search({"Symbol": "نمادآزمایی"}, "financial_report")
        self.assertEqual(result["financial_extractions"][0]["attachment_count"], 1)
        self.assertEqual(result["financial_extractions"][0]["attachment_extractions"], 1)
        stored = self.db.execute(
            "SELECT raw_json FROM company_documents WHERE source_id=?",
            (FakeCodal.SOURCE_ID,),
        )
        self.assertEqual(len(stored), 1)
        raw = json.loads(stored[0]["raw_json"])
        self.assertTrue(raw["_behzad_ai"]["document_detail"]["raw_html_preserved"])
        self.assertIn("<table>", raw["_behzad_ai"]["document_detail"]["raw_html"])
        self.assertEqual(
            raw["_behzad_ai"]["document_detail"]["raw_html_sha256"],
            hashlib.sha256(
                raw["_behzad_ai"]["document_detail"]["raw_html"].encode("utf-8")
            ).hexdigest(),
        )
        self.assertEqual(
            len(raw["_behzad_ai"]["document_detail"]["attachment_extractions"]), 1
        )

    def test_tsetmc_instrument_state_codes_set_active_flag(self):
        cases = (("A", "مجاز", 1), ("M", "ممنوع", 0), ("AS", "مجاز-تعلیق", 0))
        for index, (code, title, expected) in enumerate(cases):
            instrument_id = "STATE-" + str(index)
            ok, detail = self.svc._upsert_instrument({
                "insCode": instrument_id,
                "lVal18AFC": "نمادوضعیت" + str(index),
                "lVal30": "شرکت وضعیت",
                "cEtaval": code,
                "cEtavalTitle": title,
                "status": title,
            }, "tsetmc_cdn_unofficial")
            self.assertTrue(ok, detail)
            row = self.db.execute(
                "SELECT active,status FROM instruments WHERE instrument_id=?",
                (instrument_id,),
            )[0]
            self.assertEqual(row["active"], expected)
            self.assertEqual(row["status"], title)

    def test_unknown_active_state_is_not_falsely_marked_inactive(self):
        self.svc.collect_market_watch()
        row=self.db.execute("SELECT active FROM instruments WHERE instrument_id='1001'")[0]
        self.assertIsNone(row["active"])
        report=self.svc.quality_report(); self.assertGreaterEqual(report["instruments"],1)
    def test_document_deduplication(self):
        docs=[{"title":"گزارش","symbol":"نمادآزمایی","url":"https://example.invalid/a"}]
        a=self.svc.store_documents("codal_search_unofficial",docs,"financial_report")
        b=self.svc.store_documents("codal_search_unofficial",docs,"financial_report")
        self.assertEqual(a["saved"],1); self.assertEqual(b["duplicates"],1)

    def test_codal_financial_search_fetches_and_extracts_actual_html(self):
        result=self.svc.collect_codal_search(
            {"Symbol":"نمادآزمایی"}, "financial_report"
        )
        self.assertEqual(len(result["financial_extractions"]), 1)

        rows=self.db.execute(
            "SELECT values_json FROM codal_extracted_statement_rows"
        )
        self.assertEqual(len(rows), 1)
        self.assertIn("۱۰۰۰", rows[0]["values_json"])

        self.svc.collect_codal_search(
            {"Symbol":"نمادآزمایی"}, "financial_report"
        )
        self.assertEqual(
            len(self.db.execute(
                "SELECT id FROM codal_extracted_statement_rows"
            )),
            1,
        )


    def test_codal_corporate_events_are_persisted_with_source_timestamp_and_provenance(self):
        documents = [{
            "title": "آگهی دعوت به مجمع عمومی",
            "url": "https://www.codal.ir/Reports/LetterView.aspx?LetterId=123",
            "_behzad_ai": {
                "classification": ["assembly"],
                "metadata": {
                    "company_code": "123456",
                    "published_at": "۱۴۰۴/۰۹/۳۰ ۱۰:۱۵:۰۰",
                    "letter_code": "LETTER-123",
                },
            },
        }]
        first = self.svc._persist_codal_market_events(
            documents, "codal_search_unofficial"
        )
        self.assertEqual(first["inserted"], 1)
        self.assertFalse(first["timestamps_inferred"])
        self.assertFalse(first["synthetic_values_used"])
        second = self.svc._persist_codal_market_events(
            documents, "codal_search_unofficial"
        )
        self.assertEqual(second["duplicates"], 1)
        rows = self.db.execute(
            "SELECT subject_key,event_type,event_timestamp,source_quality,"
            "expected_value,actual_value,payload_json FROM market_events"
        )
        self.assertEqual(len(rows), 1)
        event = rows[0]
        self.assertEqual(event["subject_key"], "codal_company_code:123456")
        self.assertEqual(event["event_type"], "assembly")
        self.assertEqual(event["event_timestamp"], "۱۴۰۴/۰۹/۳۰ ۱۰:۱۵:۰۰")
        self.assertEqual(event["source_quality"], "unverified_source_metadata")
        self.assertIsNone(event["expected_value"])
        self.assertIsNone(event["actual_value"])
        payload = json.loads(event["payload_json"])
        self.assertTrue(payload["timestamp_preserved_as_reported"])
        self.assertFalse(payload["values_inferred"])

    def test_codal_events_without_identity_or_timestamp_are_not_fabricated(self):
        documents = [{
            "title": "افزایش سرمایه",
            "_behzad_ai": {
                "classification": ["capital_increase"],
                "metadata": {},
            },
        }]
        result = self.svc._persist_codal_market_events(
            documents, "codal_search_unofficial"
        )
        self.assertEqual(result["inserted"], 0)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["skipped_reasons"]["source_identity_missing"], 1)
        self.assertEqual(len(self.db.execute("SELECT event_id FROM market_events")), 0)


    def test_history_coverage_excludes_records_from_other_providers(self):
        self.svc.collect_market_watch()
        self.svc.collect_symbol_history("1001")
        # A record attributed to another provider must not count toward TSETMC coverage.
        self.db.execute(
            "UPDATE market_history_records SET source_id='codal_search_unofficial' "
            "WHERE instrument_id='1001'"
        )
        coverage = collect_history_coverage(self.db, 1)
        self.assertEqual(coverage["source_id"], "tsetmc_cdn_unofficial")
        self.assertEqual(coverage["target_instruments"], 1)
        self.assertEqual(coverage["records"], 0)
        self.assertEqual(coverage["instruments_with_history"], 0)
        self.assertEqual(coverage["instruments_without_history"], 1)
        self.assertEqual(coverage["instrument_coverage_pct"], 0.0)

    def test_history_candidates_resume_partial_and_skip_only_completed(self):
        self.svc.collect_market_watch()
        # A partial daily-history row is not a full-history completion signal.
        self.svc.collect_symbol_history("1001")
        self.assertIn("1001", select_history_candidates(self.db))
        start_history_checkpoint(self.db, "1001")
        finish_history_checkpoint(
            self.db, "1001", status="partial", records_received=1,
            records_inserted=1, records_rejected=0, source_dates=["14050101"],
            error="partial_source_history",
        )
        self.assertIn("1001", select_history_candidates(self.db))
        start_history_checkpoint(self.db, "1001")
        finish_history_checkpoint(
            self.db, "1001", status="completed", records_received=1,
            records_inserted=1, source_dates=["14050101"],
        )
        self.assertNotIn("1001", select_history_candidates(self.db))
        start_history_checkpoint(self.db, "1001")
        checkpoint = self.db.execute(
            "SELECT status,completed_at FROM market_history_ingestion_state "
            "WHERE instrument_id='1001' AND source_id='tsetmc_cdn_unofficial'"
        )[0]
        self.assertEqual(checkpoint["status"], "in_progress")
        self.assertIsNone(checkpoint["completed_at"])
        self.assertIn("1001", select_history_candidates(self.db))

    def test_database_quality_snapshot_reports_codal_extraction_gaps(self):
        with self.db.connect() as conn, conn:
            conn.execute(
                """INSERT INTO codal_extracted_statements
                   (document_id,source_hash,statement_type,table_index,
                    extraction_status,raw_table_json,extracted_at)
                   VALUES('DOC-1','HASH-1','income_statement',0,
                          'extracted','[]','2026-12-16T00:00:00+00:00')"""
            )
            statement_id = conn.execute(
                "SELECT id FROM codal_extracted_statements WHERE document_id='DOC-1'"
            ).fetchone()[0]
            conn.execute(
                """INSERT INTO codal_extracted_statement_rows
                   (statement_id,row_index,item_label,values_json,
                    canonical_mapping_status)
                   VALUES(?,0,'دارایی','{}','unmapped')""",
                (statement_id,),
            )
        snapshot = self.svc.database_quality_snapshot()
        extraction = snapshot["codal_extraction"]
        self.assertEqual(extraction["statements"]["total"], 1)
        self.assertEqual(extraction["statements"]["status_counts"], {"extracted": 1})
        self.assertEqual(extraction["statements"]["missing_reporting_date"], 1)
        self.assertEqual(extraction["statements"]["missing_unit_label"], 1)
        self.assertEqual(extraction["statements"]["rows"], 1)
        self.assertEqual(extraction["canonical_mapping_status_counts"], {"unmapped": 1})
        self.assertEqual(extraction["canonical_mapped_rows"], 0)
    def test_database_quality_snapshot_is_read_only_and_reports_real_coverage(self):
        self.svc.collect_market_watch()
        self.svc.collect_symbol_history("1001")
        start_history_checkpoint(self.db, "1001")
        finish_history_checkpoint(
            self.db, "1001", status="completed", records_received=1,
            records_inserted=1, source_dates=["14050101"]
        )
        before = self.db.execute("SELECT COUNT(*) AS n FROM data_quality_issues")[0]["n"]
        database_hash_before = hashlib.sha256(self.db.path.read_bytes()).hexdigest()
        with patch.object(
            self.db, "connect",
            side_effect=AssertionError("read-only snapshot used writable Database.connect"),
        ):
            snapshot = self.svc.database_quality_snapshot()
        database_hash_after = hashlib.sha256(self.db.path.read_bytes()).hexdigest()
        after = self.db.execute("SELECT COUNT(*) AS n FROM data_quality_issues")[0]["n"]
        self.assertEqual(database_hash_before, database_hash_after)
        self.assertTrue(snapshot["read_only"])
        self.assertFalse(snapshot["synthetic_data_used"])
        self.assertEqual(before, after)
        self.assertEqual(snapshot["market_history"]["records"], 1)
        self.assertEqual(snapshot["market_history"]["instruments_with_history"], 1)
        self.assertEqual(snapshot["market_history"]["unknown_units"], 1)
        self.assertEqual(snapshot["market_data_records"]["records"], 2)
        self.assertEqual(snapshot["tables"]["codal_extracted_statements"], 0)
        self.assertEqual(snapshot["tables"]["codal_extracted_statement_rows"], 0)
        self.assertEqual(snapshot["codal_extraction"]["statements"]["total"], 0)
        self.assertEqual(snapshot["codal_extraction"]["canonical_concepts"], 0)
        self.assertEqual(snapshot["codal_extraction"]["label_mappings"]["total"], 0)
        self.assertEqual(snapshot["identity"]["registry_records"], 0)
        checkpoint = snapshot["history_ingestion"]["sources"]["tsetmc_cdn_unofficial"]["profiles"]["tsetmc_daily_top_0_v1"]
        self.assertEqual(checkpoint["completed_instruments"], 1)
        self.assertEqual(checkpoint["pending_instruments"], 0)
        self.assertEqual(checkpoint["records_received"], 1)
        self.assertTrue(snapshot["physical_integrity"]["ok"])
        self.assertEqual(snapshot["physical_integrity"]["foreign_key_violations"], 0)
        self.assertEqual(snapshot["acceptance"], "PASS_PHYSICAL_INTEGRITY_ONLY")

if __name__=="__main__": unittest.main()
