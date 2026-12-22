"""Controlled stage-06 macroeconomic indicator catalog.

The catalog defines data contracts, not observed values. Source connection remains
explicitly awaiting_source until a provider is configured and verified.
"""
from __future__ import annotations

MACRO_INDICATOR_CATALOG = {
    "CPI_INDEX": {"name": "Consumer price index", "category": "inflation", "unit": "index", "frequencies": ("monthly",), "description": "Headline consumer price index level."},
    "CPI_INFLATION_YOY": {"name": "Consumer price inflation YoY", "category": "inflation", "unit": "percent", "frequencies": ("monthly",), "description": "Year-over-year CPI inflation."},
    "PPI_INDEX": {"name": "Producer price index", "category": "inflation", "unit": "index", "frequencies": ("monthly",), "description": "Producer price index level."},
    "PPI_INFLATION_YOY": {"name": "Producer price inflation YoY", "category": "inflation", "unit": "percent", "frequencies": ("monthly",), "description": "Year-over-year producer price inflation."},
    "POLICY_RATE": {"name": "Policy interest rate", "category": "rates", "unit": "percent", "frequencies": ("daily", "monthly", "irregular"), "description": "Official policy rate."},
    "INTERBANK_RATE": {"name": "Interbank rate", "category": "rates", "unit": "percent", "frequencies": ("daily", "weekly", "monthly"), "description": "Observed interbank funding rate."},
    "REAL_INTEREST_RATE": {"name": "Real interest rate", "category": "rates", "unit": "percent", "frequencies": ("monthly", "quarterly", "annual"), "description": "Inflation-adjusted nominal interest rate; derived only from matched frequency inputs."},
    "GOV_BOND_YIELD_2Y": {"name": "Government bond yield 2Y", "category": "rates", "unit": "percent", "frequencies": ("daily", "weekly", "monthly"), "description": "Two-year government bond yield."},
    "GOV_BOND_YIELD_10Y": {"name": "Government bond yield 10Y", "category": "rates", "unit": "percent", "frequencies": ("daily", "weekly", "monthly"), "description": "Ten-year government bond yield."},
    "GDP_REAL": {"name": "Real gross domestic product", "category": "gdp_growth", "unit": "currency_constant_prices", "frequencies": ("quarterly", "annual"), "description": "GDP at constant prices."},
    "GDP_GROWTH_YOY": {"name": "Real GDP growth YoY", "category": "gdp_growth", "unit": "percent", "frequencies": ("quarterly", "annual"), "description": "Year-over-year real GDP growth."},
    "MONETARY_BASE": {"name": "Monetary base", "category": "liquidity", "unit": "currency", "frequencies": ("monthly",), "description": "Monetary base stock."},
    "M2_MONEY_SUPPLY": {"name": "Broad money M2", "category": "liquidity", "unit": "currency", "frequencies": ("monthly",), "description": "Broad money aggregate M2."},
    "CREDIT_GROWTH_YOY": {"name": "Credit growth YoY", "category": "liquidity", "unit": "percent", "frequencies": ("monthly", "quarterly"), "description": "Year-over-year credit growth."},
    "FX_OFFICIAL": {"name": "Official FX rate", "category": "fx", "unit": "currency_per_currency", "frequencies": ("daily", "weekly", "monthly"), "description": "Official exchange rate with explicit currency pair."},
    "FX_MARKET": {"name": "Market FX rate", "category": "fx", "unit": "currency_per_currency", "frequencies": ("daily", "weekly", "monthly"), "description": "Market exchange rate with explicit currency pair and source."},
    "BUDGET_BALANCE": {"name": "Government budget balance", "category": "budget", "unit": "currency", "frequencies": ("monthly", "quarterly", "annual"), "description": "Government budget balance."},
    "BUDGET_DEFICIT_GDP": {"name": "Budget deficit to GDP", "category": "budget", "unit": "percent_of_gdp", "frequencies": ("quarterly", "annual"), "description": "Budget deficit as share of GDP."},
    "GOVERNMENT_DEBT": {"name": "General government debt", "category": "budget", "unit": "currency", "frequencies": ("quarterly", "annual"), "description": "Government debt stock."},
    "EXPORTS": {"name": "Exports", "category": "trade", "unit": "currency", "frequencies": ("monthly", "quarterly", "annual"), "description": "Exports value; currency and valuation basis required."},
    "IMPORTS": {"name": "Imports", "category": "trade", "unit": "currency", "frequencies": ("monthly", "quarterly", "annual"), "description": "Imports value; currency and valuation basis required."},
    "TRADE_BALANCE": {"name": "Trade balance", "category": "trade", "unit": "currency", "frequencies": ("monthly", "quarterly", "annual"), "description": "Exports less imports, with consistent currency and valuation basis."},
    "PMI_MANUFACTURING": {"name": "Manufacturing PMI", "category": "activity_labor", "unit": "index", "frequencies": ("monthly",), "description": "Manufacturing purchasing managers index."},
    "PMI_NON_MANUFACTURING": {"name": "Non-manufacturing PMI", "category": "activity_labor", "unit": "index", "frequencies": ("monthly",), "description": "Non-manufacturing purchasing managers index."},
    "UNEMPLOYMENT_RATE": {"name": "Unemployment rate", "category": "activity_labor", "unit": "percent", "frequencies": ("monthly", "quarterly"), "description": "Unemployment rate."},
    "COMMODITY_PRICE": {"name": "Commodity price", "category": "commodities_bonds", "unit": "price", "frequencies": ("daily", "weekly", "monthly"), "description": "Commodity price with explicit contract/grade, currency and unit."},
    "COMMODITY_INDEX": {"name": "Commodity price index", "category": "commodities_bonds", "unit": "index", "frequencies": ("daily", "weekly", "monthly"), "description": "Commodity index level."},
    "BOND_SPREAD": {"name": "Government bond spread", "category": "commodities_bonds", "unit": "percentage_points", "frequencies": ("daily", "weekly", "monthly"), "description": "Yield spread with matched maturities, currency and observation dates."},
}

def get_indicator_definition(indicator_code: str) -> dict:
    try:
        item = MACRO_INDICATOR_CATALOG[indicator_code]
    except KeyError as exc:
        raise ValueError(f"Unknown macro indicator code: {indicator_code}") from exc
    return {"indicator_code": indicator_code, **item}

def list_indicators(category: str | None = None) -> list[dict]:
    items = [get_indicator_definition(code) for code in sorted(MACRO_INDICATOR_CATALOG)]
    return [item for item in items if category is None or item["category"] == category]
