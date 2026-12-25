import csv, json, tempfile, unittest, zipfile, sys
from unittest.mock import patch
from pathlib import Path
from src.fundamentals.analysis import (calculate_ratios, analyze_earnings_quality,
    compare_peers, analyze_company_context, FundamentalAnalysisError)
from src.fundamentals.mapping import map_statement_rows
from src.fundamentals.periods import validate_statement_context, PeriodValidationError
from src.fundamentals.provenance import metric_provenance
from src.fundamentals.statement_pipeline import extract_statement_file

class TestPackage04(unittest.TestCase):
    def test_ratio_set_and_null_denominators(self):
        x=calculate_ratios({"revenue":100,"cost_of_goods_sold":60,"operating_income":20,
            "net_income":10,"total_assets":200,"total_equity":100,"total_liabilities":80,
            "current_assets":50,"current_liabilities":25,"inventory":10,
            "accounts_receivable":5,"cash_and_equivalents":15,"interest_bearing_debt":40,
            "interest_expense":4,"operating_cash_flow":12,"capital_expenditure":5,
            "shares_outstanding":10,"dividends_paid":2})["ratios"]
        self.assertAlmostEqual(x["gross_margin"],.4); self.assertAlmostEqual(x["eps"],1)
        self.assertEqual(x["free_cash_flow"],7); self.assertEqual(x["working_capital"],25)
        self.assertIsNone(calculate_ratios({"revenue":0})["ratios"]["gross_margin"])
    def test_bad_numeric_rejected(self):
        with self.assertRaises(FundamentalAnalysisError): calculate_ratios({"revenue":"not-number"})
    def test_earnings_quality_and_history(self):
        x=analyze_earnings_quality({"revenue":100,"net_income":10,"operating_cash_flow":4,
            "total_assets":50,"operating_income":12,"cost_of_goods_sold":60,
            "capital_expenditure":5},[{"period":"FY1","net_income":8,"operating_cash_flow":9},
                                     {"period":"FY2","net_income":10,"operating_cash_flow":4}])
        self.assertEqual(x["earnings_quality"]["multi_period_assessment"],"available")
        self.assertTrue(x["earnings_quality"]["operating_cash_flow_below_net_income"])
    def test_peer_comparability_blocks_period_currency_mismatch(self):
        t={"currency":"IRR","period_end":"2026-09-30","frequency":"quarterly","revenue":10}
        p=[{"company_id":"A","currency":"IRR","period_end":"2026-09-30","frequency":"quarterly","revenue":20},
           {"company_id":"B","currency":"USD","period_end":"2026-09-30","frequency":"quarterly","revenue":30}]
        x=compare_peers(t,p)
        self.assertEqual(x["comparable_count"],1); self.assertEqual(x["excluded_count"],1)
    def test_company_context_is_partial_without_sources(self):
        x=analyze_company_context(ownership={"shareholders":[]})
        self.assertEqual(x["status"],"partial"); self.assertIn("industry.industry_code",x["missing_items"])
    def test_persian_mapping_and_unmapped_preservation(self):
        x=map_statement_rows([{"label":"درآمدهای عملیاتی","value":100},{"label":"عنوان ناشناخته","value":3}])
        self.assertEqual(x["mapped_count"],1); self.assertEqual(x["unmapped_count"],1)
        self.assertEqual(x["rows"][1]["raw_row"]["value"],3)
    def test_period_context_validates_adjustment_and_dates(self):
        x=validate_statement_context({"period_start":"2026-01-01","period_end":"2026-03-31",
            "reporting_date":"2026-04-20","unit":"million","currency":"IRR",
            "frequency":"quarterly","adjustment_status":"reported"})
        self.assertEqual(x["context_status"],"validated")
        with self.assertRaises(PeriodValidationError): validate_statement_context({"period_start":"2026-04-01"})
    def test_publication_and_receipt_times_compare_as_utc_instants(self):
        context = {
            "period_start": "2026-01-01", "period_end": "2026-03-31",
            "reporting_date": "2026-04-20", "unit": "million",
            "currency": "IRR", "frequency": "quarterly",
            "adjustment_status": "reported",
            "published_at": "2026-04-20T10:00:00+03:00",
            "received_at": "2026-04-20T08:30:00+00:00",
        }
        result = validate_statement_context(context)
        self.assertEqual(result["publication_time_status"], "validated")

    def test_naive_or_malformed_publication_timestamp_is_rejected(self):
        context = {
            "period_start": "2026-01-01", "period_end": "2026-03-31",
            "reporting_date": "2026-04-20", "unit": "million",
            "currency": "IRR", "frequency": "quarterly",
            "adjustment_status": "reported",
            "published_at": "2026-04-20T10:00:00",
        }
        with self.assertRaises(PeriodValidationError):
            validate_statement_context(context)
        context["published_at"] = "2026-04-20junk"
        with self.assertRaises(PeriodValidationError):
            validate_statement_context(context)

    def test_statement_extraction_enforces_file_and_row_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.csv"
            path.write_text("label,value\nA,1\nB,2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                extract_statement_file(path, document_id="D-LIMIT", max_rows=1)
            with self.assertRaises(ValueError):
                extract_statement_file(path, document_id="D-SIZE", max_file_bytes=1)

    def test_lineage_requires_and_hashes_source_rows(self):
        x=metric_provenance(metric_id="P04-RATIO-001",value=.2,formula="net_income/revenue",
            inputs={"net_income":20,"revenue":100},source_document_ids=["doc1"],source_row_ids=["row1"])
        self.assertEqual(x["lineage_status"],"traceable"); self.assertEqual(len(x["lineage_hash"]),64)
    def test_csv_extraction(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"s.csv"
            p.write_text("label,value\nRevenue,100\n",encoding="utf-8")
            x=extract_statement_file(p,document_id="D1",source_uri="codal://D1")
            self.assertEqual(x["status"],"extracted"); self.assertEqual(x["rows"][0]["value"],"100")
    def test_json_extraction(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"s.json"; p.write_text(json.dumps({"rows":[{"label":"Revenue","value":2}]}))
            self.assertEqual(extract_statement_file(p,document_id="D2")["row_count"],1)
    def test_pdf_dependency_report_not_false_success(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"s.pdf"; p.write_bytes(b"%PDF-1.4 placeholder")
            with patch.dict(sys.modules, {"pypdf": None}):
                x=extract_statement_file(p,document_id="D3")
            self.assertEqual(x["status"],"awaiting_dependency"); self.assertEqual(x["rows"],[])
    def test_task_coverage_and_no_fake_source(self):
        from src.fundamentals.catalog import fundamental_stage04_catalog
        ids=[x["id"] for x in fundamental_stage04_catalog()]
        self.assertEqual(len(ids),len(set(ids))); self.assertGreaterEqual(len(ids),20)
        self.assertTrue(all(x["source_dependent"] for x in fundamental_stage04_catalog() if x["source_status"]=="awaiting_source"))

if __name__=="__main__": unittest.main()
