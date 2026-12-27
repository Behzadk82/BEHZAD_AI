from __future__ import annotations
import math
class FundamentalInputError(ValueError): pass
def _num(data,key):
    v=data.get(key)
    if v is None: return None
    try: x=float(v)
    except (TypeError,ValueError): raise FundamentalInputError(f"{key} must be numeric")
    if not math.isfinite(x): raise FundamentalInputError(f"{key} must be finite")
    return x
def _ratio(a,b): return None if a is None or b is None or b==0 else a/b
def calculate_financial_ratios(data):
    d=dict(data)
    revenue=_num(d,"revenue"); cogs=_num(d,"cost_of_goods_sold"); gross=_num(d,"gross_profit")
    op=_num(d,"operating_income"); net=_num(d,"net_income"); assets=_num(d,"total_assets")
    equity=_num(d,"total_equity"); liabilities=_num(d,"total_liabilities")
    ca=_num(d,"current_assets"); cl=_num(d,"current_liabilities"); inv=_num(d,"inventory")
    ar=_num(d,"accounts_receivable"); cash=_num(d,"cash_and_equivalents")
    ebit=_num(d,"ebit"); interest=_num(d,"interest_expense")
    ocf=_num(d,"operating_cash_flow"); capex=_num(d,"capital_expenditure")
    shares=_num(d,"shares_outstanding"); dividends=_num(d,"dividends_paid")
    if gross is None and revenue is not None and cogs is not None: gross=revenue-cogs
    quick=(ca-inv) if ca is not None and inv is not None else (cash+ar if cash is not None and ar is not None else None)
    fcf=ocf-capex if ocf is not None and capex is not None else None
    ratios={"gross_margin":_ratio(gross,revenue),"operating_margin":_ratio(op,revenue),
    "net_margin":_ratio(net,revenue),"return_on_assets":_ratio(net,assets),
    "return_on_equity":_ratio(net,equity),"debt_to_equity":_ratio(liabilities,equity),
    "current_ratio":_ratio(ca,cl),"quick_ratio":_ratio(quick,cl),
    "interest_coverage":_ratio(ebit,interest),"asset_turnover":_ratio(revenue,assets),
    "inventory_turnover":_ratio(cogs,inv),"receivables_turnover":_ratio(revenue,ar),
    "free_cash_flow":fcf,"eps":_ratio(net,shares),"dps":_ratio(dividends,shares)}
    return {"ratios":ratios,"available_inputs":sorted(k for k,v in d.items() if v is not None),
    "missing_ratio_count":sum(v is None for v in ratios.values()),
    "data_completeness":"partial" if any(v is None for v in ratios.values()) else "complete"}
def analyze_financial_statements(data):
    r=calculate_financial_ratios(data)["ratios"]; flags=[]
    if r["current_ratio"] is not None and r["current_ratio"]<1: flags.append("current_ratio_below_1")
    if r["debt_to_equity"] is not None and r["debt_to_equity"]>2: flags.append("high_debt_to_equity_screen")
    if r["free_cash_flow"] is not None and r["free_cash_flow"]<0: flags.append("negative_free_cash_flow")
    return {"ratios":r,"screening_flags":flags,"data_completeness":"partial" if any(v is None for v in r.values()) else "complete",
    "disclaimer":"Screening descriptors only; accounting context and peer comparison are required."}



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



# BEHZAD_PHASE_04_MULTI_PERIOD_ANALYTICS_V2

def _p04_v2_number(value, field):
    if value is None:
        return None
    if isinstance(value, bool):
        raise FundamentalInputError(f"{field} must be numeric")
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise FundamentalInputError(f"{field} must be numeric")
    if not math.isfinite(value):
        raise FundamentalInputError(f"{field} must be finite")
    return value


def _p04_v2_median(values):
    values = sorted(values)
    if not values:
        return None
    n = len(values)
    return values[n // 2] if n % 2 else (
        values[n // 2 - 1] + values[n // 2]
    ) / 2


def phase_044_industry_concentration(industry_data):
    if not isinstance(industry_data, dict):
        raise FundamentalInputError("industry_data must be a dictionary")

    competitors = industry_data.get("competitors")
    unit = industry_data.get("market_share_unit")

    if competitors is None:
        return {"status": "unavailable", "hhi": None}

    if not isinstance(competitors, (list, tuple)):
        raise FundamentalInputError("competitors must be a list")

    if not competitors:
        return {"status": "unavailable", "hhi": None}

    if unit not in ("percent", "fraction"):
        raise FundamentalInputError(
            "market_share_unit must be percent or fraction"
        )

    shares = []
    for index, item in enumerate(competitors):
        if not isinstance(item, dict):
            raise FundamentalInputError("Invalid competitor record")
        value = _p04_v2_number(
            item.get("market_share"),
            f"competitors[{index}].market_share"
        )
        if value is None or value < 0:
            raise FundamentalInputError("Invalid market share")
        if value > (100 if unit == "percent" else 1):
            raise FundamentalInputError("Market share exceeds declared scale")
        shares.append(value / 100 if unit == "percent" else value)

    total = sum(shares)
    if total > 1.000001:
        raise FundamentalInputError("Market shares exceed 100 percent")

    hhi = sum((x * 100) ** 2 for x in shares)
    complete = total >= 0.99999

    return {
        "status": "calculated",
        "hhi": hhi,
        "coverage_pct": total * 100,
        "concentration_classification": (
            "unclassified_incomplete_coverage" if not complete else
            "unconcentrated" if hhi < 1500 else
            "moderately_concentrated" if hhi < 2500 else
            "highly_concentrated"
        ),
        "method": "sum_of_squared_percentage_market_shares",
        "limitations": [
            "Only supplied competitor shares are used.",
            "Incomplete market coverage is not extrapolated."
        ]
    }


def phase_044_peer_comparison(peer_data):
    if peer_data is None or peer_data == [] or peer_data == ():
        return {
            "status": "unavailable",
            "metrics": {},
            "reason": "Peer observations were not supplied."
        }

    if isinstance(peer_data, (list, tuple)):
        peers = list(peer_data)
        metrics = sorted({
            key
            for row in peers if isinstance(row, dict)
            for key, value in row.items()
            if key != "name" and isinstance(value, (int, float))
            and not isinstance(value, bool)
        })
    elif isinstance(peer_data, dict):
        peers = peer_data.get("peers", [])
        metrics = peer_data.get("metrics", [])
        if not isinstance(peers, (list, tuple)):
            raise FundamentalInputError("peer_data.peers must be a list")
        if not isinstance(metrics, (list, tuple)):
            raise FundamentalInputError("peer_data.metrics must be a list")
    else:
        raise FundamentalInputError("peer_data must be a list or dictionary")

    result = {}
    for metric in metrics:
        values = []
        for index, peer in enumerate(peers):
            if not isinstance(peer, dict):
                raise FundamentalInputError("Invalid peer record")
            value = _p04_v2_number(
                peer.get(metric), f"peer[{index}].{metric}"
            )
            if value is not None:
                values.append({
                    "name": peer.get("name", f"peer_{index + 1}"),
                    "value": value
                })

        raw = [item["value"] for item in values]
        result[metric] = {
            "peer_count": len(raw),
            "median": _p04_v2_median(raw),
            "mean": sum(raw) / len(raw) if raw else None,
            "minimum": min(raw) if raw else None,
            "maximum": max(raw) if raw else None,
            "observations": values,
            "status": "calculated" if raw else "unavailable"
        }

    return {
        "status": (
            "calculated"
            if any(x["status"] == "calculated" for x in result.values())
            else "unavailable"
        ),
        "metrics": result,
        "limitations": [
            "Peer accounting periods, units and policies must be comparable.",
            "No missing peer values are estimated."
        ]
    }


def phase_044_ownership_concentration(ownership_data):
    if ownership_data is None:
        return {"status": "unavailable", "hhi": None}

    if not isinstance(ownership_data, dict):
        raise FundamentalInputError("ownership_data must be a dictionary")

    holders = ownership_data.get("holders")
    unit = ownership_data.get("ownership_unit")

    if not isinstance(holders, (list, tuple)) or not holders:
        return {"status": "unavailable", "hhi": None}

    if unit not in ("percent", "fraction"):
        raise FundamentalInputError(
            "ownership_unit must be percent or fraction"
        )

    shares = []
    for index, holder in enumerate(holders):
        if not isinstance(holder, dict):
            raise FundamentalInputError("Invalid ownership record")
        value = _p04_v2_number(
            holder.get("ownership"), f"holders[{index}].ownership"
        )
        if value is None or value < 0:
            raise FundamentalInputError("Invalid ownership value")
        if value > (100 if unit == "percent" else 1):
            raise FundamentalInputError("Ownership exceeds declared scale")
        shares.append(value / 100 if unit == "percent" else value)

    total = sum(shares)
    if total > 1.000001:
        raise FundamentalInputError("Ownership observations exceed 100 percent")

    return {
        "status": "calculated",
        "hhi": sum((x * 100) ** 2 for x in shares),
        "coverage_pct": total * 100,
        "largest_holder_pct": max(shares) * 100,
        "holder_count": len(shares),
        "limitations": [
            "Only supplied ownership records are used.",
            "Unobserved shareholders are not estimated."
        ]
    }


def phase_045_historical_quality_analysis(historical_statements):
    if historical_statements is None or historical_statements == []:
        return {"status": "unavailable", "periods": []}

    if not isinstance(historical_statements, (list, tuple)):
        raise FundamentalInputError("historical_statements must be a list")

    fields = (
        "revenue", "net_income", "operating_cash_flow",
        "capital_expenditure", "total_assets", "total_liabilities",
        "total_equity", "current_assets", "current_liabilities",
        "inventory"
    )

    records = []
    seen = set()
    for index, record in enumerate(historical_statements):
        if not isinstance(record, dict) or not record.get("period"):
            raise FundamentalInputError("Each historical record needs a period")
        period = str(record["period"])
        if period in seen:
            raise FundamentalInputError(f"Duplicate period: {period}")
        seen.add(period)

        values = {
            field: _p04_v2_number(
                record.get(field), f"history[{index}].{field}"
            )
            for field in fields
        }
        records.append({
            "period": period,
            "source": record.get("source"),
            "values": values
        })

    records.sort(key=lambda x: x["period"])
    output = []

    for index, record in enumerate(records):
        v = record["values"]
        prev = records[index - 1]["values"] if index else {}

        def ratio(a, b):
            return a / b if a is not None and b not in (None, 0) else None

        def growth(current, previous):
            if current is None or previous in (None, 0):
                return None
            return (current - previous) / abs(previous)

        output.append({
            "period": record["period"],
            "source": record["source"],
            **v,
            "free_cash_flow": (
                v["operating_cash_flow"] - v["capital_expenditure"]
                if v["operating_cash_flow"] is not None
                and v["capital_expenditure"] is not None else None
            ),
            "cash_conversion_ratio": ratio(
                v["operating_cash_flow"], v["net_income"]
            ),
            "accrual_ratio_to_assets": (
                (v["net_income"] - v["operating_cash_flow"])
                / v["total_assets"]
                if v["net_income"] is not None
                and v["operating_cash_flow"] is not None
                and v["total_assets"] not in (None, 0) else None
            ),
            "revenue_growth": growth(v["revenue"], prev.get("revenue")),
            "net_income_growth": growth(
                v["net_income"], prev.get("net_income")
            ),
            "working_capital": (
                v["current_assets"] - v["current_liabilities"]
                if v["current_assets"] is not None
                and v["current_liabilities"] is not None else None
            ),
            "current_ratio": ratio(
                v["current_assets"], v["current_liabilities"]
            ),
            "debt_to_equity": ratio(
                v["total_liabilities"], v["total_equity"]
            ),
            "quick_ratio": ratio(
                (
                    v["current_assets"] - v["inventory"]
                    if v["current_assets"] is not None
                    and v["inventory"] is not None else None
                ),
                v["current_liabilities"]
            ),
            "data_completeness": sum(
                x is not None for x in v.values()
            ) / len(fields)
        })

    return {
        "status": "calculated",
        "period_count": len(output),
        "periods": output,
        "limitations": [
            "Growth compares adjacent supplied observations.",
            "No missing value is imputed.",
            "Period length and accounting restatements require source review."
        ]
    }


_phase045_v2_original = phase_045_fundamental_tasks


def phase_045_fundamental_tasks(
    financial_data,
    monthly_sales=None,
    management_data=None,
    industry_data=None,
    peer_data=None,
    scenarios=None,
    historical_statements=None,
    ownership_data=None,
):
    result = _phase045_v2_original(
        financial_data=financial_data,
        monthly_sales=monthly_sales,
        management_data=management_data,
        industry_data=industry_data,
        peer_data=peer_data,
        scenarios=scenarios,
    )

    history = phase_045_historical_quality_analysis(historical_statements)
    peers = phase_044_peer_comparison(peer_data)
    concentration = phase_044_industry_concentration(industry_data or {})
    ownership = phase_044_ownership_concentration(ownership_data)

    result["historical_quality_analysis"] = history
    result["peer_comparison"] = peers
    result["industry_concentration"] = concentration
    result["ownership_concentration"] = ownership

    for task in result.get("tasks", []):
        task_id = task.get("task_id")
        if task_id == "04.5.04":
            task.setdefault("evidence", {})["historical_quality_analysis"] = history
        elif task_id == "04.5.09":
            task["evidence"] = {
                "peer_comparison": peers,
                "industry_concentration": concentration
            }
        elif task_id == "04.5.10":
            task.setdefault("evidence", {})[
                "ownership_concentration"
            ] = ownership

    result["completed"] = sum(
        task.get("status") in ("available", "calculated")
        for task in result.get("tasks", [])
    )
    result["partial_or_unavailable"] = sum(
        task.get("status") in ("partial", "unavailable")
        for task in result.get("tasks", [])
    )
    result["status"] = (
        "calculated_with_gaps"
        if result["partial_or_unavailable"] else "calculated"
    )
    return result




# BEHZAD_AI CODE 80 — Financial ratios, cash flow and working-capital analysis

def phase_046_integrated_financial_analysis(
    instrument_id,
    period,
    statements,
    source_metadata=None,
):
    """
    Structured financial analysis.
    Values are calculated only from explicitly supplied statement data.
    No currency, unit, period, or accounting-standard conversion is inferred.
    """
    import math
    import hashlib
    import json

    if instrument_id is None or str(instrument_id).strip() == "":
        raise ValueError("instrument_id is required")
    if period is None or str(period).strip() == "":
        raise ValueError("period is required")
    if not isinstance(statements, dict):
        raise TypeError("statements must be a dictionary")

    def section(*names):
        for name in names:
            value = statements.get(name)
            if isinstance(value, dict):
                return value
        return {}

    income = section("income_statement", "income", "profit_loss", "pnl")
    balance = section("balance_sheet", "balance", "financial_position")
    cash = section("cash_flow_statement", "cash_flow", "cashflow")

    def raw_value(*names):
        for source in (statements, income, balance, cash):
            for name in names:
                if name in source and source[name] is not None:
                    return source[name]
        return None

    def number(value, field):
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError(f"{field} cannot be boolean")
        try:
            result = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{field} must be numeric or null")
        if not math.isfinite(result):
            raise ValueError(f"{field} must be finite")
        return result

    def get(*names):
        value = raw_value(*names)
        return number(value, names[0]) if value is not None else None

    def ratio(numerator, denominator):
        if numerator is None or denominator is None or denominator == 0:
            return None
        result = numerator / denominator
        return result if math.isfinite(result) else None

    def subtract(a, b):
        return None if a is None or b is None else a - b

    revenue = get("revenue", "sales", "total_revenue", "operating_revenue")
    cost_of_sales = get("cost_of_sales", "cost_of_revenue", "cogs")
    gross_profit = get("gross_profit")
    if gross_profit is None and revenue is not None and cost_of_sales is not None:
        gross_profit = revenue - cost_of_sales

    operating_profit = get(
        "operating_profit", "operating_income", "ebit"
    )
    net_income = get("net_income", "profit_for_period", "net_profit")
    interest_expense = get("interest_expense", "finance_costs")
    total_assets = get("total_assets", "assets")
    current_assets = get("current_assets")
    inventory = get("inventory", "inventories")
    cash_equivalents = get(
        "cash_and_equivalents", "cash", "cash_equivalents"
    )
    receivables = get("accounts_receivable", "trade_receivables", "receivables")
    current_liabilities = get("current_liabilities")
    total_liabilities = get("total_liabilities", "liabilities")
    total_equity = get("total_equity", "equity", "shareholders_equity")
    short_term_debt = get("short_term_debt", "current_borrowings")
    long_term_debt = get("long_term_debt", "non_current_borrowings")
    total_debt = get("total_debt", "borrowings")
    if total_debt is None and (
        short_term_debt is not None or long_term_debt is not None
    ):
        total_debt = (short_term_debt or 0.0) + (long_term_debt or 0.0)

    operating_cash_flow = get(
        "operating_cash_flow", "cash_from_operations", "net_cash_operating"
    )
    capital_expenditure = get(
        "capital_expenditure", "capex", "purchase_of_property_plant_equipment"
    )
    if capital_expenditure is not None:
        capital_expenditure = abs(capital_expenditure)

    average_assets = get("average_assets")
    average_equity = get("average_equity")
    average_inventory = get("average_inventory")
    average_receivables = get("average_receivables")
    average_payables = get("average_payables")
    cost_of_goods_sold = cost_of_sales
    accounts_payable = get("accounts_payable", "trade_payables", "payables")

    working_capital = subtract(current_assets, current_liabilities)
    net_debt = subtract(total_debt, cash_equivalents)
    quick_assets = (
        None if current_assets is None or inventory is None
        else current_assets - inventory
    )

    ratios = {
        "gross_margin": ratio(gross_profit, revenue),
        "operating_margin": ratio(operating_profit, revenue),
        "net_margin": ratio(net_income, revenue),
        "current_ratio": ratio(current_assets, current_liabilities),
        "quick_ratio": ratio(quick_assets, current_liabilities),
        "cash_ratio": ratio(cash_equivalents, current_liabilities),
        "debt_to_equity": ratio(total_debt, total_equity),
        "liabilities_to_assets": ratio(total_liabilities, total_assets),
        "debt_to_assets": ratio(total_debt, total_assets),
        "return_on_assets": ratio(
            net_income, average_assets if average_assets is not None else total_assets
        ),
        "return_on_equity": ratio(
            net_income, average_equity if average_equity is not None else total_equity
        ),
        "interest_coverage": ratio(operating_profit, interest_expense),
        "operating_cash_flow_to_net_income": ratio(
            operating_cash_flow, net_income
        ),
        "asset_turnover": ratio(
            revenue, average_assets if average_assets is not None else total_assets
        ),
        "inventory_turnover": ratio(
            cost_of_goods_sold,
            average_inventory if average_inventory is not None else inventory
        ),
        "receivables_turnover": ratio(
            revenue,
            average_receivables if average_receivables is not None else receivables
        ),
        "payables_turnover": ratio(
            cost_of_goods_sold,
            average_payables if average_payables is not None else accounts_payable
        ),
    }

    efficiency_days = {
        "inventory_days": (
            None if ratios["inventory_turnover"] in (None, 0)
            else 365.0 / ratios["inventory_turnover"]
        ),
        "receivables_days": (
            None if ratios["receivables_turnover"] in (None, 0)
            else 365.0 / ratios["receivables_turnover"]
        ),
        "payables_days": (
            None if ratios["payables_turnover"] in (None, 0)
            else 365.0 / ratios["payables_turnover"]
        ),
    }

    free_cash_flow = (
        None if operating_cash_flow is None or capital_expenditure is None
        else operating_cash_flow - capital_expenditure
    )

    metadata = source_metadata if isinstance(source_metadata, dict) else {}
    provenance_payload = {
        "instrument_id": str(instrument_id),
        "period": str(period),
        "statements": statements,
        "source_metadata": metadata,
    }
    try:
        fingerprint = hashlib.sha256(
            json.dumps(
                provenance_payload,
                sort_keys=True,
                ensure_ascii=False,
                default=str,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
    except Exception:
        fingerprint = None

    return {
        "instrument_id": instrument_id,
        "period": period,
        "ratios": ratios,
        "cash_flow": {
            "operating_cash_flow": operating_cash_flow,
            "capital_expenditure": capital_expenditure,
            "free_cash_flow": free_cash_flow,
        },
        "financial_position": {
            "working_capital": working_capital,
            "net_debt": net_debt,
            "total_assets": total_assets,
            "total_liabilities": total_liabilities,
            "total_equity": total_equity,
        },
        "efficiency_days": efficiency_days,
        "source_metadata": metadata,
        "provenance": {
            "fingerprint": fingerprint,
            "source_metadata_supplied": bool(metadata),
            "unit_conversion_performed": False,
            "currency_conversion_performed": False,
            "period_conversion_performed": False,
        },
    }

def phase_047_financial_statement_reconciliation(
    instrument_id,
    period,
    statements,
    tolerance=0.01,
    source_metadata=None,
):
    """
    Reconcile explicitly supplied income, balance-sheet and cash-flow data.
    Does not infer missing accounting values or convert units/currencies.
    """
    import math
    import hashlib
    import json

    if instrument_id is None or str(instrument_id).strip() == "":
        raise ValueError("instrument_id is required")
    if period is None or str(period).strip() == "":
        raise ValueError("period is required")
    if not isinstance(statements, dict):
        raise TypeError("statements must be a dictionary")
    if isinstance(tolerance, bool):
        raise ValueError("tolerance must be numeric")
    try:
        tolerance = float(tolerance)
    except (TypeError, ValueError):
        raise ValueError("tolerance must be numeric")
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("tolerance must be finite and non-negative")

    def section(*names):
        for name in names:
            value = statements.get(name)
            if isinstance(value, dict):
                return value
        return {}

    income = section("income_statement", "income", "profit_loss", "pnl")
    balance = section("balance_sheet", "balance", "financial_position")
    cash = section("cash_flow_statement", "cash_flow", "cashflow")

    def read(source, *names):
        for name in names:
            if name in source and source[name] is not None:
                value = source[name]
                if isinstance(value, bool):
                    raise ValueError(f"{name} cannot be boolean")
                try:
                    value = float(value)
                except (TypeError, ValueError):
                    raise ValueError(f"{name} must be numeric or null")
                if not math.isfinite(value):
                    raise ValueError(f"{name} must be finite")
                return value
        return None

    def result(check_id, label, left, right, equation):
        if left is None or right is None:
            return {
                "check_id": check_id,
                "label": label,
                "status": "insufficient_data",
                "left_value": left,
                "right_value": right,
                "difference": None,
                "equation": equation,
            }
        difference = left - right
        passed = abs(difference) <= tolerance
        return {
            "check_id": check_id,
            "label": label,
            "status": "pass" if passed else "mismatch",
            "left_value": left,
            "right_value": right,
            "difference": difference,
            "equation": equation,
        }

    checks = []

    assets = read(balance, "total_assets", "assets")
    liabilities = read(balance, "total_liabilities", "liabilities")
    equity = read(balance, "total_equity", "equity", "shareholders_equity")

    if assets is not None and liabilities is not None and equity is not None:
        checks.append(result(
            "BS_001",
            "Balance sheet equation",
            assets,
            liabilities + equity,
            "assets = liabilities + equity",
        ))

    current_assets = read(balance, "current_assets")
    noncurrent_assets = read(
        balance, "non_current_assets", "noncurrent_assets"
    )
    if assets is not None and current_assets is not None and noncurrent_assets is not None:
        checks.append(result(
            "BS_002",
            "Asset classification reconciliation",
            assets,
            current_assets + noncurrent_assets,
            "total_assets = current_assets + non_current_assets",
        ))

    current_liabilities = read(balance, "current_liabilities")
    noncurrent_liabilities = read(
        balance, "non_current_liabilities", "noncurrent_liabilities"
    )
    if liabilities is not None and current_liabilities is not None and noncurrent_liabilities is not None:
        checks.append(result(
            "BS_003",
            "Liability classification reconciliation",
            liabilities,
            current_liabilities + noncurrent_liabilities,
            "total_liabilities = current_liabilities + non_current_liabilities",
        ))

    revenue = read(income, "revenue", "sales", "total_revenue", "operating_revenue")
    cost = read(income, "cost_of_sales", "cost_of_revenue", "cogs")
    gross_profit = read(income, "gross_profit")
    if revenue is not None and cost is not None and gross_profit is not None:
        checks.append(result(
            "IS_001",
            "Gross profit reconciliation",
            gross_profit,
            revenue - cost,
            "gross_profit = revenue - cost_of_sales",
        ))

    operating_profit = read(income, "operating_profit", "operating_income", "ebit")
    operating_expenses = read(
        income, "operating_expenses", "total_operating_expenses"
    )
    if revenue is not None and cost is not None and operating_expenses is not None and operating_profit is not None:
        checks.append(result(
            "IS_002",
            "Operating profit reconciliation",
            operating_profit,
            revenue - cost - operating_expenses,
            "operating_profit = revenue - cost_of_sales - operating_expenses",
        ))

    net_income = read(income, "net_income", "profit_for_period", "net_profit")
    pretax_income = read(income, "profit_before_tax", "pretax_income")
    income_tax = read(income, "income_tax_expense", "tax_expense")
    if net_income is not None and pretax_income is not None and income_tax is not None:
        checks.append(result(
            "IS_003",
            "Net income reconciliation",
            net_income,
            pretax_income - income_tax,
            "net_income = profit_before_tax - income_tax_expense",
        ))

    opening_cash = read(
        cash, "opening_cash", "cash_at_beginning", "cash_beginning_period"
    )
    closing_cash = read(
        cash, "closing_cash", "cash_at_end", "cash_end_period"
    )
    net_change_cash = read(
        cash, "net_change_in_cash", "net_cash_change", "change_in_cash"
    )
    if opening_cash is not None and closing_cash is not None and net_change_cash is not None:
        checks.append(result(
            "CF_001",
            "Cash movement reconciliation",
            closing_cash,
            opening_cash + net_change_cash,
            "closing_cash = opening_cash + net_change_in_cash",
        ))

    operating_cash = read(
        cash, "operating_cash_flow", "cash_from_operations", "net_cash_operating"
    )
    investing_cash = read(
        cash, "investing_cash_flow", "cash_from_investing", "net_cash_investing"
    )
    financing_cash = read(
        cash, "financing_cash_flow", "cash_from_financing", "net_cash_financing"
    )
    fx_effect = read(
        cash, "fx_effect_on_cash", "effect_of_exchange_rate_on_cash"
    )
    if (
        net_change_cash is not None
        and operating_cash is not None
        and investing_cash is not None
        and financing_cash is not None
    ):
        expected = operating_cash + investing_cash + financing_cash
        equation = "net_change_in_cash = operating + investing + financing"
        if fx_effect is not None:
            expected += fx_effect
            equation += " + fx_effect_on_cash"
        checks.append(result(
            "CF_002",
            "Cash flow components reconciliation",
            net_change_cash,
            expected,
            equation,
        ))

    metadata = source_metadata if isinstance(source_metadata, dict) else {}
    payload = {
        "instrument_id": str(instrument_id),
        "period": str(period),
        "statements": statements,
        "source_metadata": metadata,
        "tolerance": tolerance,
    }
    fingerprint = hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            default=str,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    counts = {
        "pass": sum(x["status"] == "pass" for x in checks),
        "mismatch": sum(x["status"] == "mismatch" for x in checks),
        "insufficient_data": sum(
            x["status"] == "insufficient_data" for x in checks
        ),
    }

    return {
        "instrument_id": instrument_id,
        "period": period,
        "checks": checks,
        "summary": {
            "total_checks": len(checks),
            **counts,
            "overall_status": (
                "mismatch" if counts["mismatch"]
                else "pass" if checks and not counts["insufficient_data"]
                else "insufficient_data"
            ),
        },
        "provenance": {
            "fingerprint": fingerprint,
            "source_metadata": metadata,
            "unit_conversion_performed": False,
            "currency_conversion_performed": False,
            "period_conversion_performed": False,
        },
    }

def phase_048_earnings_quality_analysis(
    instrument_id,
    periods,
    source_metadata=None,
    receivables_growth_warning=0.10,
    inventory_growth_warning=0.15,
):
    """
    Multi-period earnings quality analysis using supplied financial statements.
    Periods must be supplied in chronological order.
    Diagnostic flags are not fraud findings or investment signals.
    """
    import math
    import hashlib
    import json

    if instrument_id is None or str(instrument_id).strip() == "":
        raise ValueError("instrument_id is required")
    if not isinstance(periods, (list, tuple)):
        raise TypeError("periods must be a list or tuple")
    if isinstance(receivables_growth_warning, bool) or isinstance(inventory_growth_warning, bool):
        raise ValueError("warning thresholds must be numeric")

    try:
        receivables_growth_warning = float(receivables_growth_warning)
        inventory_growth_warning = float(inventory_growth_warning)
    except (TypeError, ValueError):
        raise ValueError("warning thresholds must be numeric")

    if (
        not math.isfinite(receivables_growth_warning)
        or not math.isfinite(inventory_growth_warning)
        or receivables_growth_warning < 0
        or inventory_growth_warning < 0
    ):
        raise ValueError("warning thresholds must be finite and non-negative")

    def section(record, *names):
        for name in names:
            value = record.get(name)
            if isinstance(value, dict):
                return value
        return {}

    def read(source, *names, fallback=None):
        for container in ((source,) if fallback is None else (source, fallback)):
            for name in names:
                if name in container and container[name] is not None:
                    value = container[name]
                    if isinstance(value, bool):
                        raise ValueError(f"{name} cannot be boolean")
                    try:
                        value = float(value)
                    except (TypeError, ValueError):
                        raise ValueError(f"{name} must be numeric or null")
                    if not math.isfinite(value):
                        raise ValueError(f"{name} must be finite")
                    return value
        return None

    def divide(a, b):
        if a is None or b is None or b == 0:
            return None
        value = a / b
        return value if math.isfinite(value) else None

    def growth(current, previous):
        if current is None or previous is None or previous == 0:
            return None
        value = (current - previous) / abs(previous)
        return value if math.isfinite(value) else None

    results = []

    for index, record in enumerate(periods):
        if not isinstance(record, dict):
            raise TypeError(f"periods[{index}] must be a dictionary")

        period = record.get("period")
        if period is None or str(period).strip() == "":
            raise ValueError(f"periods[{index}] requires period")

        income = section(
            record, "income_statement", "income", "profit_loss", "pnl"
        )
        balance = section(
            record, "balance_sheet", "balance", "financial_position"
        )
        cash = section(
            record, "cash_flow_statement", "cash_flow", "cashflow"
        )

        revenue = read(
            income, "revenue", "sales", "total_revenue", "operating_revenue", fallback=record
        )
        net_income = read(
            income, "net_income", "profit_for_period", "net_profit", fallback=record
        )
        operating_profit = read(
            income, "operating_profit", "operating_income", "ebit", fallback=record
        )
        operating_cash_flow = read(
            cash, "operating_cash_flow", "cash_from_operations", "net_cash_operating", fallback=record
        )
        total_assets = read(balance, "total_assets", "assets", fallback=record)
        average_assets = read(balance, "average_assets", fallback=record)
        receivables = read(
            balance, "accounts_receivable", "trade_receivables", "receivables", fallback=record
        )
        inventory = read(balance, "inventory", "inventories", fallback=record)
        current_assets = read(balance, "current_assets", fallback=record)
        current_liabilities = read(balance, "current_liabilities", fallback=record)

        accruals = (
            None if net_income is None or operating_cash_flow is None
            else net_income - operating_cash_flow
        )
        asset_base = average_assets if average_assets is not None else total_assets

        accrual_ratio = divide(accruals, asset_base)
        cash_conversion = divide(operating_cash_flow, net_income)
        operating_cash_to_revenue = divide(operating_cash_flow, revenue)
        operating_margin = divide(operating_profit, revenue)
        net_margin = divide(net_income, revenue)
        working_capital = (
            None if current_assets is None or current_liabilities is None
            else current_assets - current_liabilities
        )

        results.append({
            "period": period,
            "revenue": revenue,
            "net_income": net_income,
            "operating_profit": operating_profit,
            "operating_cash_flow": operating_cash_flow,
            "total_assets": total_assets,
            "receivables": receivables,
            "inventory": inventory,
            "working_capital": working_capital,
            "accruals": accruals,
            "accrual_ratio": accrual_ratio,
            "cash_conversion_ratio": cash_conversion,
            "operating_cash_to_revenue": operating_cash_to_revenue,
            "operating_margin": operating_margin,
            "net_margin": net_margin,
        })

    comparisons = []
    warnings = []

    for index in range(1, len(results)):
        previous = results[index - 1]
        current = results[index]

        revenue_growth = growth(current["revenue"], previous["revenue"])
        receivables_growth = growth(
            current["receivables"], previous["receivables"]
        )
        inventory_growth = growth(
            current["inventory"], previous["inventory"]
        )
        net_income_growth = growth(
            current["net_income"], previous["net_income"]
        )
        operating_cash_growth = growth(
            current["operating_cash_flow"], previous["operating_cash_flow"]
        )

        comparison = {
            "from_period": previous["period"],
            "to_period": current["period"],
            "revenue_growth": revenue_growth,
            "receivables_growth": receivables_growth,
            "inventory_growth": inventory_growth,
            "net_income_growth": net_income_growth,
            "operating_cash_flow_growth": operating_cash_growth,
            "receivables_growth_minus_revenue_growth": (
                None if receivables_growth is None or revenue_growth is None
                else receivables_growth - revenue_growth
            ),
            "inventory_growth_minus_revenue_growth": (
                None if inventory_growth is None or revenue_growth is None
                else inventory_growth - revenue_growth
            ),
        }
        comparisons.append(comparison)

        if (
            receivables_growth is not None
            and revenue_growth is not None
            and receivables_growth - revenue_growth > receivables_growth_warning
        ):
            warnings.append({
                "period": current["period"],
                "code": "RECEIVABLES_GROWTH_EXCEEDS_REVENUE",
                "status": "review_required",
                "observed_difference": receivables_growth - revenue_growth,
                "threshold": receivables_growth_warning,
            })

        if (
            inventory_growth is not None
            and revenue_growth is not None
            and inventory_growth - revenue_growth > inventory_growth_warning
        ):
            warnings.append({
                "period": current["period"],
                "code": "INVENTORY_GROWTH_EXCEEDS_REVENUE",
                "status": "review_required",
                "observed_difference": inventory_growth - revenue_growth,
                "threshold": inventory_growth_warning,
            })

    for item in results:
        if (
            item["net_income"] is not None
            and item["net_income"] > 0
            and item["operating_cash_flow"] is not None
            and item["operating_cash_flow"] < 0
        ):
            warnings.append({
                "period": item["period"],
                "code": "POSITIVE_EARNINGS_NEGATIVE_OPERATING_CASH",
                "status": "review_required",
            })

        if (
            item["accrual_ratio"] is not None
            and item["accrual_ratio"] > 0.10
        ):
            warnings.append({
                "period": item["period"],
                "code": "HIGH_POSITIVE_ACCRUAL_RATIO",
                "status": "review_required",
                "observed_value": item["accrual_ratio"],
                "threshold": 0.10,
            })

    observed_fields = (
        "revenue", "net_income", "operating_profit", "operating_cash_flow",
        "total_assets", "receivables", "inventory", "working_capital",
    )
    any_observed_values = any(
        item[field] is not None for item in results for field in observed_fields
    )

    metadata = source_metadata if isinstance(source_metadata, dict) else {}
    payload = {
        "instrument_id": str(instrument_id),
        "periods": periods,
        "source_metadata": metadata,
        "receivables_growth_warning": receivables_growth_warning,
        "inventory_growth_warning": inventory_growth_warning,
    }
    fingerprint = hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            default=str,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    return {
        "instrument_id": instrument_id,
        "period_count": len(results),
        "periods": results,
        "comparisons": comparisons,
        "warnings": warnings,
        "summary": {
            "comparison_count": len(comparisons),
            "warning_count": len(warnings),
            "status": "review_required" if warnings else (
                "analyzed" if any_observed_values else "insufficient_data"
            ),
        },
        "provenance": {
            "fingerprint": fingerprint,
            "source_metadata": metadata,
            "period_order_assumed_as_supplied": True,
            "unit_conversion_performed": False,
            "currency_conversion_performed": False,
        },
        "interpretation_limit": (
            "Warnings identify accounting patterns requiring review; "
            "they do not establish manipulation, fraud, or investment signals."
        ),
    }

def phase_049_operating_scenario_analysis(
    instrument_id,
    period,
    base_financials,
    scenarios,
    source_metadata=None,
):
    """
    Explicit-assumption operating scenarios.
    No forecast assumption is generated internally.
    """
    import math
    import hashlib
    import json

    if instrument_id is None or str(instrument_id).strip() == "":
        raise ValueError("instrument_id is required")
    if period is None or str(period).strip() == "":
        raise ValueError("period is required")
    if not isinstance(base_financials, dict):
        raise TypeError("base_financials must be a dictionary")
    if not isinstance(scenarios, dict) or not scenarios:
        raise ValueError("scenarios must be a non-empty dictionary")

    def numeric(mapping, key, required=False):
        value = mapping.get(key)
        if value is None:
            if required:
                raise ValueError(f"{key} is required")
            return None
        if isinstance(value, bool):
            raise ValueError(f"{key} cannot be boolean")
        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{key} must be numeric")
        if not math.isfinite(value):
            raise ValueError(f"{key} must be finite")
        return value

    base_keys = (
        "revenue",
        "cost_of_sales",
        "operating_expenses",
        "depreciation_amortization",
        "interest_expense",
        "tax_rate",
        "operating_cash_flow",
        "capital_expenditure",
    )
    base = {
        key: numeric(base_financials, key, required=(key == "revenue"))
        for key in base_keys
    }

    if base["revenue"] < 0:
        raise ValueError("revenue cannot be negative")
    if base["tax_rate"] is not None and not 0 <= base["tax_rate"] <= 1:
        raise ValueError("tax_rate must be between 0 and 1")

    results = {}

    for scenario_name, assumptions in scenarios.items():
        if not isinstance(assumptions, dict):
            raise TypeError(f"scenario {scenario_name} must be a dictionary")

        allowed = {
            "revenue_growth",
            "cost_of_sales_growth",
            "operating_expenses_growth",
            "depreciation_amortization_growth",
            "interest_expense_growth",
            "tax_rate",
            "operating_cash_flow_growth",
            "capital_expenditure_growth",
        }
        unknown = set(assumptions) - allowed
        if unknown:
            raise ValueError(
                f"unsupported assumptions in {scenario_name}: {sorted(unknown)}"
            )

        rates = {}
        for key in allowed:
            rates[key] = numeric(assumptions, key)

        scenario_revenue = None
        if base["revenue"] is not None:
            growth_rate = rates["revenue_growth"]
            if growth_rate is None:
                raise ValueError(
                    f"{scenario_name}.revenue_growth is required"
                )
            if growth_rate < -1:
                raise ValueError("revenue_growth cannot be below -100%")
            scenario_revenue = base["revenue"] * (1 + growth_rate)

        def project(base_key, assumption_key):
            initial = base[base_key]
            rate = rates[assumption_key]
            if initial is None or rate is None:
                return None
            if rate < -1:
                raise ValueError(f"{assumption_key} cannot be below -100%")
            return initial * (1 + rate)

        scenario_cost = project(
            "cost_of_sales", "cost_of_sales_growth"
        )
        scenario_opex = project(
            "operating_expenses", "operating_expenses_growth"
        )
        scenario_da = project(
            "depreciation_amortization",
            "depreciation_amortization_growth",
        )
        scenario_interest = project(
            "interest_expense", "interest_expense_growth"
        )
        scenario_cfo = project(
            "operating_cash_flow", "operating_cash_flow_growth"
        )
        scenario_capex = project(
            "capital_expenditure", "capital_expenditure_growth"
        )

        gross_profit = (
            None if scenario_revenue is None or scenario_cost is None
            else scenario_revenue - scenario_cost
        )
        operating_profit = (
            None if gross_profit is None or scenario_opex is None
            else gross_profit - scenario_opex
        )
        ebitda = (
            None if operating_profit is None or scenario_da is None
            else operating_profit + scenario_da
        )
        pretax_profit = (
            None if operating_profit is None or scenario_interest is None
            else operating_profit - scenario_interest
        )

        tax_rate = rates["tax_rate"]
        if tax_rate is None:
            tax_rate = base["tax_rate"]

        tax_expense = (
            None if pretax_profit is None or tax_rate is None
            else max(pretax_profit, 0) * tax_rate
        )
        net_income = (
            None if pretax_profit is None or tax_expense is None
            else pretax_profit - tax_expense
        )
        free_cash_flow = (
            None if scenario_cfo is None or scenario_capex is None
            else scenario_cfo - scenario_capex
        )

        def divide(a, b):
            if a is None or b is None or b == 0:
                return None
            value = a / b
            return value if math.isfinite(value) else None

        results[str(scenario_name)] = {
            "assumptions": dict(assumptions),
            "projected_financials": {
                "revenue": scenario_revenue,
                "cost_of_sales": scenario_cost,
                "gross_profit": gross_profit,
                "operating_expenses": scenario_opex,
                "operating_profit": operating_profit,
                "depreciation_amortization": scenario_da,
                "ebitda": ebitda,
                "interest_expense": scenario_interest,
                "pretax_profit": pretax_profit,
                "tax_rate": tax_rate,
                "tax_expense": tax_expense,
                "net_income": net_income,
                "operating_cash_flow": scenario_cfo,
                "capital_expenditure": scenario_capex,
                "free_cash_flow": free_cash_flow,
            },
            "margins": {
                "gross_margin": divide(gross_profit, scenario_revenue),
                "operating_margin": divide(operating_profit, scenario_revenue),
                "ebitda_margin": divide(ebitda, scenario_revenue),
                "net_margin": divide(net_income, scenario_revenue),
            },
        }

    metadata = source_metadata if isinstance(source_metadata, dict) else {}
    payload = {
        "instrument_id": str(instrument_id),
        "period": str(period),
        "base_financials": base_financials,
        "scenarios": scenarios,
        "source_metadata": metadata,
    }
    fingerprint = hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            default=str,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    return {
        "instrument_id": instrument_id,
        "period": period,
        "base_financials": base,
        "scenarios": results,
        "scenario_count": len(results),
        "provenance": {
            "fingerprint": fingerprint,
            "source_metadata": metadata,
            "assumptions_generated": False,
            "unit_conversion_performed": False,
            "currency_conversion_performed": False,
        },
        "interpretation_limit": (
            "Outputs are conditional calculations based solely on supplied "
            "base financials and scenario assumptions, not predictions."
        ),
    }
