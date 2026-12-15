import unittest,sqlite3
from pathlib import Path
from src.fundamentals.engine import calculate_financial_ratios,analyze_financial_statements,FundamentalInputError
from src.valuation.engine import dcf_value,ddm_value,relative_valuation,nav_value,sensitivity_grid,ValuationInputError
from src.macro.engine import real_interest_rate,yoy_change,correlation,rolling_correlation,beta,MacroInputError
class FundamentalTests(unittest.TestCase):
 def test_ratios(self):
  r=calculate_financial_ratios({"revenue":100,"cost_of_goods_sold":60,"operating_income":20,"net_income":10,"total_assets":200,"total_equity":100,"total_liabilities":100,"current_assets":80,"current_liabilities":40,"inventory":20,"accounts_receivable":10,"cash_and_equivalents":30,"ebit":20,"interest_expense":5,"operating_cash_flow":18,"capital_expenditure":8,"shares_outstanding":10,"dividends_paid":2})
  self.assertAlmostEqual(r["ratios"]["gross_margin"],.4); self.assertEqual(r["ratios"]["free_cash_flow"],10); self.assertEqual(r["ratios"]["eps"],1)
 def test_missing(self):
  r=calculate_financial_ratios({"revenue":100}); self.assertIsNone(r["ratios"]["net_margin"]); self.assertEqual(r["data_completeness"],"partial")
 def test_bad_input(self):
  with self.assertRaises(FundamentalInputError): calculate_financial_ratios({"revenue":"bad"})
 def test_screen(self):
  r=analyze_financial_statements({"current_assets":10,"current_liabilities":20,"operating_cash_flow":1,"capital_expenditure":3})
  self.assertIn("current_ratio_below_1",r["screening_flags"])
class ValuationTests(unittest.TestCase):
 def test_dcf(self): self.assertGreater(dcf_value([100,110,120],.1,.02)["intrinsic_value"],0)
 def test_dcf_bad(self):
  with self.assertRaises(ValuationInputError): dcf_value([1,2],.03,.04)
 def test_ddm(self): self.assertAlmostEqual(ddm_value(5,.1,.05),100)
 def test_relative(self): self.assertEqual(relative_valuation(10,8,4,12)["implied_value_per_share"],17)
 def test_nav(self): self.assertEqual(nav_value([100,50],30,6)["nav_per_share"],20)
 def test_sensitivity(self): self.assertEqual(len(sensitivity_grid([10,12],[.1,.12],[.01,.02])["rows"]),2)
class MacroTests(unittest.TestCase):
 def test_real_rate(self): self.assertAlmostEqual(real_interest_rate(.1,.05),1.1/1.05-1)
 def test_yoy(self): self.assertAlmostEqual(yoy_change([100,110,120],2),.2)
 def test_corr(self): self.assertAlmostEqual(correlation([1,2,3],[2,4,6]),1)
 def test_roll(self): self.assertEqual(len(rolling_correlation([1,2,3,4],[2,4,6,8],3)),2)
 def test_beta(self): self.assertAlmostEqual(beta([2,4,6],[1,2,3]),2)
 def test_bad_series(self):
  with self.assertRaises(MacroInputError): correlation([1,2],[1])
 def test_zero_base(self):
  with self.assertRaises(MacroInputError): yoy_change([0,1],1)
class MigrationTests(unittest.TestCase):
 def test_migration(self):
  sql=Path(__file__).resolve().parents[1]/"database/schema/0005_fundamental_valuation_macro.sql"
  with sqlite3.connect(":memory:") as c:
   c.executescript(sql.read_text()); cols={r[1] for r in c.execute("pragma table_info(financial_research_artifacts)")}
   self.assertTrue({"artifact_id","domain","subject_key","period","data_hash","payload_json","created_at"}<=cols)
if __name__=="__main__": unittest.main()

import unittest
from src.fundamentals.engine import FundamentalInputError


class Phase04AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.data = {
            "revenue": 1000,
            "cost_of_goods_sold": 600,
            "operating_expenses": 150,
            "operating_income": 250,
            "net_income": 180,
            "interest_expense": 20,
            "total_assets": 1500,
            "current_assets": 500,
            "total_liabilities": 700,
            "current_liabilities": 250,
            "long_term_debt": 450,
            "total_equity": 800,
            "cash_and_equivalents": 100,
            "inventory": 120,
            "accounts_receivable": 90,
            "operating_cash_flow": 220,
            "investing_cash_flow": -100,
            "financing_cash_flow": -50,
            "capital_expenditure": 80,
            "shares_outstanding": 100,
            "dividends_paid": 50,
            "ebit": 250,
            "market_value": 2000,
            "intrinsic_value": 1800,
        }

    def test_041_statements(self):
        from src.fundamentals.engine import phase_041_financial_statements
        r = phase_041_financial_statements(self.data)
        self.assertEqual(r["income_statement"]["gross_profit"], 400)
        self.assertEqual(r["income_statement"]["eps"], 1.8)
        self.assertEqual(r["income_statement"]["dps"], 0.5)
        self.assertEqual(r["cash_flow_statement"]["free_cash_flow"], 140)

    def test_042_position_and_ratios(self):
        from src.fundamentals.engine import phase_042_financial_position
        r = phase_042_financial_position(self.data)
        self.assertEqual(r["working_capital"], 250)
        self.assertEqual(r["current_ratio"], 2)
        self.assertAlmostEqual(r["debt_to_equity"], 0.875)
        self.assertEqual(r["free_cash_flow"], 140)

    def test_043_missing_data_stays_missing(self):
        from src.fundamentals.engine import phase_043_management_ownership_events
        r = phase_043_management_ownership_events({})
        self.assertEqual(r["status"], "partial")
        self.assertIsNone(r["management_assessment"])

    def test_044_industry_missing_data(self):
        from src.fundamentals.engine import phase_044_business_industry_competition
        r = phase_044_business_industry_competition({})
        self.assertEqual(r["status"], "partial")
        self.assertIn("competitive_advantage", r["missing_items"])

    def test_045_all_tasks_registered(self):
        from src.fundamentals.engine import phase_045_fundamental_tasks
        r = phase_045_fundamental_tasks(
            self.data,
            monthly_sales=[
                {"period": "2026-01", "sales": 100},
                {"period": "2026-02", "sales": 120},
            ],
            management_data={"management_assessment": "provided"},
            industry_data={"development_projects": []},
            peer_data=[],
            scenarios={"base": {}},
        )
        self.assertEqual(r["task_count"], 12)
        self.assertEqual(len(r["tasks"]), 12)
        self.assertFalse(r["trading_signal"])

    def test_045_duplicate_month_rejected(self):
        from src.fundamentals.engine import phase_045_fundamental_tasks
        with self.assertRaises(FundamentalInputError):
            phase_045_fundamental_tasks(
                self.data,
                monthly_sales=[
                    {"period": "2026-01", "sales": 10},
                    {"period": "2026-01", "sales": 20},
                ],
            )

    def test_invalid_non_finite_data_rejected(self):
        from src.fundamentals.engine import phase_041_financial_statements
        bad = dict(self.data)
        bad["revenue"] = float("nan")
        with self.assertRaises(FundamentalInputError):
            phase_041_financial_statements(bad)



# BEHZAD_PHASE_05_TESTS
import unittest as _unittest
from src.valuation.engine import (
    ValuationExtensionInputError,
    valuation_dcf_fcff, valuation_dcf_fcfe, valuation_gordon_growth,
    valuation_residual_income, valuation_multiple,
    valuation_comparable_companies, valuation_precedent_transactions,
    valuation_sotp, valuation_asset_based, valuation_liquidation,
    valuation_enterprise_value, valuation_eva, valuation_sensitivity,
    valuation_scenarios, valuation_stage_05_catalog, valuation_stage_05_execute,
)

class ValuationStage05Tests(_unittest.TestCase):
    def test_fcff_dcf(self):
        r = valuation_dcf_fcff({
            "fcff_forecast": [100, 110], "wacc": 0.10,
            "cash": 20, "debt": 30, "shares_outstanding": 10
        })
        self.assertAlmostEqual(r["value"], (100/1.1 + 110/1.21 - 10)/10)

    def test_fcfe_dcf(self):
        r = valuation_dcf_fcfe({
            "fcfe_forecast": [100, 100], "cost_of_equity": 0.10,
            "shares_outstanding": 10
        })
        self.assertAlmostEqual(r["value"], (100/1.1 + 100/1.21)/10)

    def test_gordon_growth(self):
        r = valuation_gordon_growth({
            "dividend_next_year": 5, "cost_of_equity": 0.12, "growth_rate": 0.02
        })
        self.assertAlmostEqual(r["value"], 50)

    def test_residual_income(self):
        r = valuation_residual_income({
            "book_value_per_share": 20, "cost_of_equity": 0.10,
            "eps_forecast": [4, 4], "dividend_forecast": [1, 1]
        })
        self.assertGreater(r["value"], 20)

    def test_multiple(self):
        r = valuation_multiple({"metric": 10, "multiple": 5, "shares_outstanding": 2})
        self.assertEqual(r["value"], 25)

    def test_comparables(self):
        r = valuation_comparable_companies({
            "target_metric": 10, "comparables": [{"multiple": 4}, {"multiple": 6}]
        })
        self.assertEqual(r["value"], 50)

    def test_precedent_transactions(self):
        r = valuation_precedent_transactions({
            "target_metric": 10, "transactions": [{"multiple": 5}, {"multiple": 7}]
        })
        self.assertEqual(r["value"], 60)

    def test_sotp(self):
        r = valuation_sotp({
            "segments": [{"name": "A", "value": 100}, {"name": "B", "value": 50}],
            "net_debt": 20, "shares_outstanding": 13
        })
        self.assertAlmostEqual(r["value"], 10)

    def test_asset_based(self):
        r = valuation_asset_based({
            "total_assets": 150, "total_liabilities": 50,
            "shares_outstanding": 10
        })
        self.assertEqual(r["value"], 10)

    def test_liquidation(self):
        r = valuation_liquidation({
            "assets": [{"amount": 100, "recovery_rate": 0.8}],
            "liabilities": 30, "liquidation_costs": 10
        })
        self.assertEqual(r["value"], 40)

    def test_enterprise_value(self):
        r = valuation_enterprise_value({
            "market_cap": 100, "debt": 30, "cash": 10
        })
        self.assertEqual(r["value"], 120)

    def test_eva(self):
        r = valuation_eva({"nopat": 20, "invested_capital": 100, "wacc": 0.1})
        self.assertEqual(r["value"], 10)

    def test_sensitivity(self):
        r = valuation_sensitivity({"base_value": 100, "changes": [-10, 0, 10]})
        self.assertEqual([x["value"] for x in r["results"]], [90, 100, 110])

    def test_scenarios(self):
        r = valuation_scenarios({"scenarios": [
            {"name": "bear", "value": 80, "probability": 0.25},
            {"name": "base", "value": 100, "probability": 0.5},
            {"name": "bull", "value": 120, "probability": 0.25},
        ]})
        self.assertEqual(r["value"], 100)

    def test_missing_data_is_not_fabricated(self):
        r = valuation_stage_05_execute({})
        self.assertEqual(len(r["results"]), 14)
        self.assertTrue(all(x["status"] == "unavailable" for x in r["results"]))

    def test_invalid_growth_rejected(self):
        with self.assertRaises(ValuationExtensionInputError):
            valuation_gordon_growth({
                "dividend_next_year": 5, "cost_of_equity": 0.1, "growth_rate": 0.1
            })

    def test_catalog_traceability(self):
        catalog = valuation_stage_05_catalog()
        self.assertEqual(len(catalog), 14)
        self.assertEqual(len({x["id"] for x in catalog}), 14)
