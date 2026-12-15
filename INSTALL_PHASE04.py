from pathlib import Path
from datetime import datetime
import ast
import shutil

ROOT = Path.cwd()
ENGINE = ROOT / "src/fundamentals/engine.py"
INIT = ROOT / "src/fundamentals/__init__.py"
TESTS = ROOT / "tests/test_finance_bundle.py"

for p in (ENGINE, INIT, TESTS):
    if not p.is_file():
        raise SystemExit(f"MISSING: {p}")

engine = ENGINE.read_text(encoding="utf-8")
init = INIT.read_text(encoding="utf-8")
tests = TESTS.read_text(encoding="utf-8")

MARKER = "BEHZAD_PHASE_04_FUNDAMENTAL_COMPLETE"
if MARKER in engine:
    raise SystemExit("PHASE 04 ALREADY INSTALLED")

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
for p in (ENGINE, INIT, TESTS):
    b = p.with_name(p.name + ".pre_04_" + stamp)
    shutil.copy2(p, b)
    print("BACKUP:", b.relative_to(ROOT))

source = r'''

# BEHZAD_PHASE_04_FUNDAMENTAL_COMPLETE

def _p04_number(data, key, required=False):
    value = data.get(key)
    if value is None:
        if required:
            raise FundamentalInputError(f"{key} is required")
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise FundamentalInputError(f"{key} must be numeric")
    if not math.isfinite(value):
        raise FundamentalInputError(f"{key} must be finite")
    return value


def _p04_ratio(numerator, denominator):
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator


def phase_041_financial_statements(data):
    if not isinstance(data, dict):
        raise FundamentalInputError("data must be a dictionary")

    keys = (
        "revenue", "cost_of_goods_sold", "operating_expenses",
        "operating_income", "net_income", "interest_expense",
        "income_tax", "total_assets", "current_assets",
        "non_current_assets", "total_liabilities",
        "current_liabilities", "long_term_debt",
        "total_equity", "cash_and_equivalents",
        "inventory", "accounts_receivable", "accounts_payable",
        "operating_cash_flow", "investing_cash_flow",
        "financing_cash_flow", "capital_expenditure",
        "shares_outstanding", "dividends_paid"
    )
    values = {key: _p04_number(data, key) for key in keys}

    revenue = values["revenue"]
    cogs = values["cost_of_goods_sold"]
    operating_income = values["operating_income"]
    net_income = values["net_income"]

    gross_profit = (
        revenue - cogs
        if revenue is not None and cogs is not None else None
    )

    eps = _p04_ratio(net_income, values["shares_outstanding"])
    dps = _p04_ratio(
        values["dividends_paid"], values["shares_outstanding"]
    )

    gross_margin = _p04_ratio(gross_profit, revenue)
    operating_margin = _p04_ratio(operating_income, revenue)
    net_margin = _p04_ratio(net_income, revenue)

    return {
        "income_statement": {
            "revenue": revenue,
            "cost_of_goods_sold": cogs,
            "gross_profit": gross_profit,
            "operating_expenses": values["operating_expenses"],
            "operating_income": operating_income,
            "interest_expense": values["interest_expense"],
            "income_tax": values["income_tax"],
            "net_income": net_income,
            "eps": eps,
            "dps": dps,
            "gross_margin": gross_margin,
            "operating_margin": operating_margin,
            "net_margin": net_margin,
        },
        "balance_sheet": {
            "total_assets": values["total_assets"],
            "current_assets": values["current_assets"],
            "non_current_assets": values["non_current_assets"],
            "total_liabilities": values["total_liabilities"],
            "current_liabilities": values["current_liabilities"],
            "long_term_debt": values["long_term_debt"],
            "total_equity": values["total_equity"],
            "cash_and_equivalents": values["cash_and_equivalents"],
            "inventory": values["inventory"],
            "accounts_receivable": values["accounts_receivable"],
            "accounts_payable": values["accounts_payable"],
        },
        "cash_flow_statement": {
            "operating_cash_flow": values["operating_cash_flow"],
            "investing_cash_flow": values["investing_cash_flow"],
            "financing_cash_flow": values["financing_cash_flow"],
            "capital_expenditure": values["capital_expenditure"],
            "free_cash_flow": (
                values["operating_cash_flow"] -
                values["capital_expenditure"]
                if values["operating_cash_flow"] is not None
                and values["capital_expenditure"] is not None
                else None
            ),
        },
        "status": "calculated",
        "missing_fields": [
            key for key, value in values.items() if value is None
        ],
    }


def phase_042_financial_position(data):
    statements = phase_041_financial_statements(data)
    b = statements["balance_sheet"]
    cf = statements["cash_flow_statement"]

    current_assets = b["current_assets"]
    current_liabilities = b["current_liabilities"]
    inventory = b["inventory"]
    cash = b["cash_and_equivalents"]
    receivables = b["accounts_receivable"]
    assets = b["total_assets"]
    liabilities = b["total_liabilities"]
    equity = b["total_equity"]
    debt = b["long_term_debt"]
    ebit = _p04_number(data, "ebit")
    interest = _p04_number(data, "interest_expense")

    working_capital = (
        current_assets - current_liabilities
        if current_assets is not None and current_liabilities is not None
        else None
    )

    quick_assets = None
    if current_assets is not None and inventory is not None:
        quick_assets = current_assets - inventory
        if cash is not None:
            quick_assets = cash + (
                receivables if receivables is not None else 0
            ) + max(0, current_assets - inventory - (
                cash + (receivables or 0)
            ))

    return {
        "working_capital": working_capital,
        "current_ratio": _p04_ratio(current_assets, current_liabilities),
        "quick_ratio": _p04_ratio(quick_assets, current_liabilities),
        "debt_to_assets": _p04_ratio(liabilities, assets),
        "debt_to_equity": _p04_ratio(liabilities, equity),
        "long_term_debt_to_equity": _p04_ratio(debt, equity),
        "interest_coverage": _p04_ratio(ebit, interest),
        "book_value": equity,
        "free_cash_flow": cf["free_cash_flow"],
        "cash_dividends": _p04_number(data, "dividends_paid"),
        "turnover_inputs": {
            "inventory": b["inventory"],
            "accounts_receivable": b["accounts_receivable"],
            "total_assets": assets,
            "cost_of_goods_sold": _p04_number(data, "cost_of_goods_sold"),
            "revenue": _p04_number(data, "revenue"),
        },
        "status": "calculated",
    }


def phase_043_management_ownership_events(data):
    if not isinstance(data, dict):
        raise FundamentalInputError("data must be a dictionary")

    allowed = (
        "management_assessment",
        "corporate_governance",
        "ownership_structure",
        "capital_increase",
        "dividend_distribution",
        "asset_revaluation",
        "bankruptcy_risk_assessment",
        "cost_of_capital",
        "evidence",
        "source",
        "as_of",
    )

    result = {key: data.get(key) for key in allowed}
    result["missing_items"] = [
        key for key in allowed
        if key not in ("evidence", "source", "as_of")
        and data.get(key) is None
    ]
    result["status"] = (
        "available" if not result["missing_items"] else "partial"
    )
    return result


def phase_044_business_industry_competition(data):
    if not isinstance(data, dict):
        raise FundamentalInputError("data must be a dictionary")

    fields = (
        "competitive_advantage",
        "business_model",
        "industry_analysis",
        "peer_comparison",
        "management_quality",
        "corporate_governance",
        "development_projects",
        "financial_scenarios",
        "market_share",
        "pricing_power",
        "capacity",
        "utilization_rate",
        "domestic_sales",
        "export_sales",
        "raw_material_risks",
        "customer_concentration",
        "supplier_concentration",
    )

    result = {key: data.get(key) for key in fields}
    result["missing_items"] = [
        key for key in fields if data.get(key) is None
    ]
    result["status"] = (
        "available" if not result["missing_items"] else "partial"
    )
    return result


def phase_045_fundamental_tasks(
    financial_data,
    monthly_sales=None,
    management_data=None,
    industry_data=None,
    peer_data=None,
    scenarios=None,
):
    statements = phase_041_financial_statements(financial_data)
    position = phase_042_financial_position(financial_data)

    income = statements["income_statement"]
    balance = statements["balance_sheet"]
    cashflow = statements["cash_flow_statement"]

    tasks = []

    def add(task_id, name, status, evidence, source):
        tasks.append({
            "task_id": task_id,
            "name": name,
            "status": status,
            "evidence": evidence,
            "source": source,
        })

    add(
        "04.5.01", "income_profit_eps_dps",
        "available" if income["revenue"] is not None else "partial",
        income, "04.1"
    )

    add(
        "04.5.02", "balance_debt_assets_cashflow",
        "available" if balance["total_assets"] is not None else "partial",
        {"balance_sheet": balance, "cash_flow": cashflow},
        "04.1"
    )

    add(
        "04.5.03", "financial_ratios",
        "calculated", position, "04.2"
    )

    quality = {
        "net_income": income["net_income"],
        "operating_cash_flow": cashflow["operating_cash_flow"],
        "free_cash_flow": cashflow["free_cash_flow"],
        "cash_flow_to_net_income": _p04_ratio(
            cashflow["operating_cash_flow"], income["net_income"]
        ),
        "negative_free_cash_flow": (
            cashflow["free_cash_flow"] < 0
            if cashflow["free_cash_flow"] is not None else None
        ),
        "status": "partial",
        "limitation": "Multi-period earnings quality requires historical statements.",
    }

    add(
        "04.5.04", "earnings_quality_working_capital_costs_margins",
        "available" if quality["cash_flow_to_net_income"] is not None else "partial",
        {
            "earnings_quality": quality,
            "working_capital": position["working_capital"],
            "gross_margin": income["gross_margin"],
            "operating_margin": income["operating_margin"],
            "net_margin": income["net_margin"],
            "production_cost": income["cost_of_goods_sold"],
        },
        "04.1/04.2"
    )

    sales_result = None
    if monthly_sales is not None:
        if not isinstance(monthly_sales, (list, tuple)):
            raise FundamentalInputError(
                "monthly_sales must be a list of records"
            )
        sales_result = []
        seen = set()
        for row in monthly_sales:
            if not isinstance(row, dict):
                raise FundamentalInputError(
                    "monthly sales rows must be dictionaries"
                )
            period = row.get("period")
            if period is None:
                raise FundamentalInputError(
                    "monthly sales period is required"
                )
            if period in seen:
                raise FundamentalInputError(
                    f"duplicate monthly sales period: {period}"
                )
            seen.add(period)
            sales_result.append({
                "period": period,
                "sales": _p04_number(row, "sales", required=True),
                "source": row.get("source"),
            })

    add(
        "04.5.05", "monthly_sales_and_period_comparison",
        "available" if sales_result is not None else "unavailable",
        sales_result, "monthly_sales_input"
    )

    growth = None
    if isinstance(monthly_sales, (list, tuple)) and len(monthly_sales) >= 2:
        ordered = sorted(monthly_sales, key=lambda x: str(x["period"]))
        first = _p04_number(ordered[0], "sales", required=True)
        last = _p04_number(ordered[-1], "sales", required=True)
        growth = _p04_ratio(last - first, abs(first))

    add(
        "04.5.06", "revenue_and_profit_growth",
        "calculated" if growth is not None else "unavailable",
        {
            "monthly_sales_growth": growth,
            "net_income": income["net_income"],
        },
        "financial_history"
    )

    add(
        "04.5.07", "free_cash_flow",
        "available" if cashflow["free_cash_flow"] is not None else "unavailable",
        cashflow, "04.1"
    )

    valuation_inputs = {
        "book_value": position["book_value"],
        "market_value": _p04_number(financial_data, "market_value"),
        "shares_outstanding": _p04_number(
            financial_data, "shares_outstanding"
        ),
        "intrinsic_value": financial_data.get("intrinsic_value"),
    }

    add(
        "04.5.08", "intrinsic_and_market_value",
        "partial" if valuation_inputs["market_value"] is None
        or valuation_inputs["intrinsic_value"] is None else "available",
        valuation_inputs, "04.1/04.2"
    )

    add(
        "04.5.09", "peer_comparison_and_industry",
        "available" if peer_data is not None else "unavailable",
        {"peer_data": peer_data, "industry_data": industry_data},
        "04.4"
    )

    management = phase_043_management_ownership_events(
        management_data or {}
    )
    add(
        "04.5.10", "competitive_advantage_risks_management_governance",
        management["status"], management, "04.3"
    )

    industry = phase_044_business_industry_competition(
        industry_data or {}
    )
    add(
        "04.5.11", "development_projects",
        "available" if industry["development_projects"] is not None
        else "unavailable",
        industry["development_projects"], "04.4"
    )

    add(
        "04.5.12", "financial_scenario_forecasts",
        "available" if scenarios is not None else "unavailable",
        scenarios, "scenario_input"
    )

    return {
        "status": "calculated",
        "stage": "04",
        "tasks": tasks,
        "task_count": len(tasks),
        "completed": sum(
            x["status"] in ("available", "calculated")
            for x in tasks
        ),
        "partial_or_unavailable": sum(
            x["status"] in ("partial", "unavailable")
            for x in tasks
        ),
        "statements": statements,
        "financial_position": position,
        "management_ownership_events": management,
        "business_industry_competition": industry,
        "trading_signal": False,
        "investment_recommendation": False,
    }
'''

engine_new = engine.rstrip() + "\n\n" + source + "\n"

exports = (
    "\nfrom .engine import (\n"
    "    phase_041_financial_statements,\n"
    "    phase_042_financial_position,\n"
    "    phase_043_management_ownership_events,\n"
    "    phase_044_business_industry_competition,\n"
    "    phase_045_fundamental_tasks,\n"
    ")\n"
)
init_new = init.rstrip() + exports + "\n"

test_block = r'''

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
'''

if "class Phase04AcceptanceTests" in tests:
    raise SystemExit("Phase 04 tests already exist")

tests_new = tests.rstrip() + "\n\nimport unittest\nfrom src.fundamentals.engine import FundamentalInputError\n" + test_block + "\n"

ast.parse(engine_new)
ast.parse(init_new)
ast.parse(tests_new)

ENGINE.write_text(engine_new, encoding="utf-8")
INIT.write_text(init_new, encoding="utf-8")
TESTS.write_text(tests_new, encoding="utf-8")

print("PHASE 04.1-04.5 SOURCE INTEGRATED")
print("UPDATED:", ENGINE.relative_to(ROOT))
print("UPDATED:", INIT.relative_to(ROOT))
print("UPDATED:", TESTS.relative_to(ROOT))
print("NO NEW DATABASE")
print("NO DATABASE MIGRATION")
print("NO NEW SOURCE MODULE")
