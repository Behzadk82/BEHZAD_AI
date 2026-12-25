import unittest
from src.valuation.integration import (
    ValuationIntegrationError, assemble_valuation_inputs, select_peer_set,
    validate_valuation_context, compare_valuation_methods,
)

class TestPackage05(unittest.TestCase):
    def financial(self, **kw):
        x={"currency":"IRR","unit":"million","as_of_date":"2026-12-01",
           "period_end":"2026-09-30","source_document_id":"DOC-F1",
           "source_row_id":"ROW-F1","source_uri":"codal://DOC-F1","fcff":120}
        x.update(kw); return x
    def market(self, **kw):
        x={"currency":"IRR","unit":"million","as_of_date":"2026-12-01",
           "source_document_id":"MKT-1","source_row_id":"PX-1",
           "source_uri":"market://snapshot/1","cash":40}
        x.update(kw); return x
    def test_auto_input_binding_with_full_lineage(self):
        x=assemble_valuation_inputs(self.financial(),self.market(),{
            "fcff_forecast_1":{"source":"financial","field":"fcff"},
            "cash":{"source":"market","field":"cash"}})
        self.assertEqual(x["status"],"resolved"); self.assertEqual(x["inputs"],{"fcff_forecast_1":120,"cash":40})
        self.assertEqual(x["lineage"]["cash"]["source_row_id"],"PX-1")
    def test_input_binding_rejects_missing_lineage(self):
        m=self.market(); m.pop("source_uri")
        with self.assertRaises(ValuationIntegrationError):
            assemble_valuation_inputs(self.financial(),m,{"cash":{"source":"market","field":"cash"}})
    def test_input_binding_rejects_currency_or_date_mismatch(self):
        m=self.market(currency="USD")
        with self.assertRaises(ValuationIntegrationError):
            assemble_valuation_inputs(self.financial(),m,{"fcff":{"source":"financial","field":"fcff"},"cash":{"source":"market","field":"cash"}})
    def test_peer_set_filters_context_duplicates_and_lineage(self):
        target={"company_id":"T","industry_code":"A1","currency":"IRR","period_end":"2026-09-30","frequency":"annual","valuation_basis":"EV/EBITDA"}
        base={"industry_code":"A1","currency":"IRR","period_end":"2026-09-30","frequency":"annual","valuation_basis":"EV/EBITDA","source_document_id":"D","source_row_id":"R","source_uri":"x"}
        peers=[dict(base,company_id="P1",multiple=5),dict(base,company_id="P2",multiple=7),dict(base,company_id="P2",multiple=8),dict(base,company_id="P3",currency="USD",multiple=6),dict(base,company_id="P4",multiple=4,source_uri=None)]
        x=select_peer_set(target,peers,metric="multiple")
        self.assertEqual(x["status"],"ready"); self.assertEqual(x["peer_count"],2)
        self.assertEqual(x["benchmark_median"],6); self.assertEqual(x["excluded_count"],3)
    def test_invalid_peer_metric_is_excluded_with_reason(self):
        target = {"company_id": "T", "industry_code": "A1", "currency": "IRR",
                  "period_end": "2026-09-30", "frequency": "annual",
                  "valuation_basis": "EV/EBITDA"}
        base = {"industry_code": "A1", "currency": "IRR", "period_end": "2026-09-30",
                "frequency": "annual", "valuation_basis": "EV/EBITDA",
                "source_document_id": "D", "source_row_id": "R", "source_uri": "x"}
        peers = [dict(base, company_id="P1", multiple="not-numeric"),
                 dict(base, company_id="P2", multiple=6)]
        result = select_peer_set(target, peers, metric="multiple", min_peers=1)
        self.assertEqual(result["peer_count"], 1)
        self.assertEqual(result["excluded"][0]["reason"], "invalid_metric")

    def test_peer_set_rejects_invalid_selection_limits(self):
        target = {"industry_code": "A1", "currency": "IRR", "period_end": "2026-09-30",
                  "frequency": "annual", "valuation_basis": "P/E"}
        for kwargs in ({"min_peers": 0}, {"max_period_days": -1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValuationIntegrationError):
                select_peer_set(target, [], metric="pe", **kwargs)

    def test_peer_set_insufficient_never_fabricates(self):
        target={"company_id":"T","industry_code":"A1","currency":"IRR","period_end":"2026-09-30","frequency":"annual","valuation_basis":"P/E"}
        x=select_peer_set(target,[],metric="pe")
        self.assertEqual(x["status"],"insufficient_peers"); self.assertIsNone(x["benchmark_median"])
        self.assertEqual(x["source_status"],"awaiting_source")
    def test_fcff_context_requires_wacc_and_fcff(self):
        c={"currency":"IRR","unit":"million","period_end":"2026-09-30","frequency":"annual","valuation_date":"2026-12-01","period_basis":"annual","cash_flow_basis":"FCFF","discount_rate_basis":"WACC","discount_rate":.25,"terminal_growth":.05}
        self.assertEqual(validate_valuation_context("DCF_FCFF",c)["status"],"validated")
        c["discount_rate_basis"]="COST_OF_EQUITY"
        with self.assertRaises(ValuationIntegrationError): validate_valuation_context("DCF_FCFF",c)
    def test_fcfe_context_and_rate_growth_constraints(self):
        c={"currency":"IRR","unit":"million","period_end":"2026-09-30","frequency":"annual","valuation_date":"2026-12-01","period_basis":"annual","cash_flow_basis":"FCFE","discount_rate_basis":"COST_OF_EQUITY","discount_rate":.2,"terminal_growth":.03}
        self.assertEqual(validate_valuation_context("DCF_FCFE",c)["status"],"validated")
        c["terminal_growth"]=.2
        with self.assertRaises(ValuationIntegrationError): validate_valuation_context("DCF_FCFE",c)
    def test_period_after_valuation_date_rejected(self):
        c={"currency":"IRR","unit":"million","period_end":"2027-01-01","frequency":"annual","valuation_date":"2026-12-01","period_basis":"annual"}
        with self.assertRaises(ValuationIntegrationError): validate_valuation_context("RELATIVE",c)
    def test_cross_method_comparison_flags_divergence(self):
        r=[{"method":"DCF","value":100,"currency":"IRR","unit":"per_share"},{"method":"MULTIPLE","value":160,"currency":"IRR","unit":"per_share"}]
        x=compare_valuation_methods(r,tolerance_pct=25)
        self.assertEqual(x["status"],"review_required"); self.assertAlmostEqual(x["dispersion_pct"],(60/130)*100)
    def test_cross_method_comparison_rejects_mixed_units(self):
        r=[{"method":"DCF","value":100,"currency":"IRR","unit":"per_share"},{"method":"MULTIPLE","value":160,"currency":"USD","unit":"per_share"}]
        with self.assertRaises(ValuationIntegrationError): compare_valuation_methods(r)
    def test_cross_method_comparison_requires_two_methods(self):
        with self.assertRaises(ValuationIntegrationError): compare_valuation_methods([{"method":"DCF","value":100,"currency":"IRR","unit":"per_share"}])

if __name__ == "__main__": unittest.main()
