"""Stage 04 fundamental-analysis gaps and contract guarantees.

Eight public engine functions had no test reference at all
(`phase_044_industry_concentration`, `phase_044_peer_comparison`,
`phase_044_ownership_concentration`, `phase_045_historical_quality_analysis`,
`phase_046_integrated_financial_analysis`,
`phase_047_financial_statement_reconciliation`,
`phase_048_earnings_quality_analysis`, `phase_049_operating_scenario_analysis`),
and two error types were never exercised. The tests below pin real behaviour:
computed values, explicit unavailable states, rejection of unverifiable input and
the rule that nothing is imputed or converted.

They also pin two Stage 04 fixes: `phase_048_earnings_quality_analysis` now reads
flat statement keys (as its siblings do) instead of silently returning an
all-null result, and it reports `insufficient_data` instead of `analyzed` when no
period actually carries an observable value.
"""

from __future__ import annotations

import math

import pytest

from src.fundamentals.engine import (
    FundamentalInputError,
    phase_044_industry_concentration,
    phase_044_ownership_concentration,
    phase_044_peer_comparison,
    phase_045_historical_quality_analysis,
    phase_046_integrated_financial_analysis,
    phase_047_financial_statement_reconciliation,
    phase_048_earnings_quality_analysis,
    phase_049_operating_scenario_analysis,
)
from src.fundamentals.mapping import MappingInputError, map_statement_rows
from src.fundamentals.statement_pipeline import StatementExtractionError, extract_statement_file

SOURCE_METADATA = {"source_id": "SOURCE-TEST", "source_timestamp": "2026-01-02T00:00:00+00:00"}


def _walk(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key, item
            yield from _walk(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _walk(item)


def test_industry_concentration_calculates_hhi_for_complete_coverage():
    result = phase_044_industry_concentration(
        {
            "market_share_unit": "percent",
            "competitors": [
                {"name": "A", "market_share": 50},
                {"name": "B", "market_share": 30},
                {"name": "C", "market_share": 20},
            ],
        }
    )

    assert result["status"] == "calculated"
    assert result["hhi"] == pytest.approx(2500 + 900 + 400)
    assert result["coverage_pct"] == pytest.approx(100.0)
    assert result["concentration_classification"] == "highly_concentrated"
    assert result["method"] == "sum_of_squared_percentage_market_shares"


def test_industry_concentration_does_not_extrapolate_incomplete_coverage():
    result = phase_044_industry_concentration(
        {"market_share_unit": "fraction", "competitors": [{"market_share": 0.5}]}
    )

    assert result["coverage_pct"] == pytest.approx(50.0)
    assert result["concentration_classification"] == "unclassified_incomplete_coverage"


def test_industry_concentration_reports_unavailable_without_competitors():
    assert phase_044_industry_concentration({}) == {"status": "unavailable", "hhi": None}


@pytest.mark.parametrize(
    "payload",
    [
        "not-a-dict",
        {"competitors": "not-a-list"},
        {"competitors": [{"market_share": 101}], "market_share_unit": "percent"},
        {"competitors": [{"market_share": 1.5}], "market_share_unit": "fraction"},
        {"competitors": [{"market_share": 0.6}, {"market_share": 0.6}], "market_share_unit": "fraction"},
        {"competitors": [{"market_share": 50}]},
        {"competitors": ["bad"], "market_share_unit": "percent"},
    ],
)
def test_industry_concentration_rejects_unverifiable_input(payload):
    with pytest.raises(FundamentalInputError):
        phase_044_industry_concentration(payload)


def test_peer_comparison_calculates_median_and_means():
    result = phase_044_peer_comparison(
        [
            {"name": "A", "pe": 10, "margin": 0.2},
            {"name": "B", "pe": 20, "margin": 0.3},
            {"name": "C", "pe": 30},
        ]
    )

    assert result["status"] == "calculated"
    assert result["metrics"]["pe"]["peer_count"] == 3
    assert result["metrics"]["pe"]["median"] == 20
    assert result["metrics"]["pe"]["mean"] == 20
    assert result["metrics"]["margin"]["peer_count"] == 2
    assert result["metrics"]["margin"]["maximum"] == 0.3
    assert [item["name"] for item in result["metrics"]["pe"]["observations"]] == ["A", "B", "C"]


def test_peer_comparison_uses_declared_metrics_for_mapping_input():
    result = phase_044_peer_comparison(
        {"peers": [{"name": "A", "pe": 12}], "metrics": ["pe", "missing"]}
    )

    assert result["status"] == "calculated"
    assert result["metrics"]["pe"]["status"] == "calculated"
    assert result["metrics"]["missing"]["status"] == "unavailable"


def test_peer_comparison_reports_unavailable_without_peers():
    assert phase_044_peer_comparison([])["status"] == "unavailable"
    assert phase_044_peer_comparison(None)["status"] == "unavailable"


def test_peer_comparison_rejects_bad_input():
    with pytest.raises(FundamentalInputError):
        phase_044_peer_comparison("not-a-list")
    with pytest.raises(FundamentalInputError):
        phase_044_peer_comparison({"peers": "bad", "metrics": ["pe"]})
    with pytest.raises(FundamentalInputError):
        phase_044_peer_comparison([{"pe": float("nan")}])


def test_ownership_concentration_calculates_hhi_and_largest_holder():
    result = phase_044_ownership_concentration(
        {
            "ownership_unit": "percent",
            "holders": [{"ownership": 60}, {"ownership": 40}],
        }
    )

    assert result["status"] == "calculated"
    assert result["hhi"] == pytest.approx(3600 + 1600)
    assert result["largest_holder_pct"] == pytest.approx(60.0)
    assert result["holder_count"] == 2
    assert result["coverage_pct"] == pytest.approx(100.0)


def test_ownership_concentration_reports_unavailable_without_holders():
    assert phase_044_ownership_concentration(None) == {"status": "unavailable", "hhi": None}
    assert phase_044_ownership_concentration({"holders": []}) == {
        "status": "unavailable",
        "hhi": None,
    }


def test_ownership_concentration_rejects_bad_input():
    with pytest.raises(FundamentalInputError):
        phase_044_ownership_concentration([])
    with pytest.raises(FundamentalInputError):
        phase_044_ownership_concentration({"holders": [{"ownership": 10}]})
    with pytest.raises(FundamentalInputError):
        phase_044_ownership_concentration(
            {"ownership_unit": "percent", "holders": [{"ownership": 70}, {"ownership": 40}]}
        )


def test_historical_quality_analysis_calculates_growth_and_ratios():
    result = phase_045_historical_quality_analysis(
        [
            {
                "period": "1401/12",
                "source": "SOURCE-A",
                "revenue": 1000,
                "net_income": 100,
                "operating_cash_flow": 120,
                "capital_expenditure": 20,
                "total_assets": 2000,
                "current_assets": 500,
                "current_liabilities": 250,
                "inventory": 100,
            },
            {
                "period": "1402/12",
                "source": "SOURCE-B",
                "revenue": 1200,
                "net_income": 150,
                "operating_cash_flow": 90,
                "capital_expenditure": 30,
                "total_assets": 2500,
                "current_assets": 600,
                "current_liabilities": 300,
                "inventory": 150,
            },
        ]
    )

    assert result["status"] == "calculated"
    assert result["period_count"] == 2
    first, second = result["periods"]
    assert first["free_cash_flow"] == pytest.approx(100.0)
    assert first["cash_conversion_ratio"] == pytest.approx(1.2)
    assert first["current_ratio"] == pytest.approx(2.0)
    assert first["quick_ratio"] == pytest.approx(1.6)
    assert first["data_completeness"] == pytest.approx(0.8)
    assert first["revenue_growth"] is None  # nothing precedes the first period
    assert second["revenue_growth"] == pytest.approx(0.2)
    assert second["net_income_growth"] == pytest.approx(0.5)
    assert second["accrual_ratio_to_assets"] == pytest.approx((150 - 90) / 2500)
    assert second["source"] == "SOURCE-B"


def test_historical_quality_analysis_sorts_periods_and_rejects_duplicates():
    result = phase_045_historical_quality_analysis(
        [{"period": "1402/12", "revenue": 200}, {"period": "1401/12", "revenue": 100}]
    )

    assert [item["period"] for item in result["periods"]] == ["1401/12", "1402/12"]
    assert result["periods"][1]["revenue_growth"] == pytest.approx(1.0)

    with pytest.raises(FundamentalInputError):
        phase_045_historical_quality_analysis(
            [{"period": "1401/12"}, {"period": "1401/12"}]
        )


def test_historical_quality_analysis_rejects_bad_input():
    assert phase_045_historical_quality_analysis(None) == {"status": "unavailable", "periods": []}
    with pytest.raises(FundamentalInputError):
        phase_045_historical_quality_analysis({"period": "1401/12"})
    with pytest.raises(FundamentalInputError):
        phase_045_historical_quality_analysis([{"revenue": 100}])


BASE_STATEMENTS = {
    "revenue": 1000,
    "cost_of_sales": 600,
    "net_income": 150,
    "total_assets": 2000,
    "current_assets": 500,
    "current_liabilities": 250,
    "inventory": 100,
    "total_liabilities": 900,
    "total_equity": 1100,
    "operating_cash_flow": 180,
    "capital_expenditure": -60,
    "accounts_receivable": 200,
}


def test_integrated_financial_analysis_calculates_ratios_from_supplied_data():
    result = phase_046_integrated_financial_analysis(
        "IRO1TEST", "1402/12", BASE_STATEMENTS, SOURCE_METADATA
    )

    ratios = result["ratios"]
    assert ratios["gross_margin"] == pytest.approx(0.4)
    assert ratios["net_margin"] == pytest.approx(0.15)
    assert ratios["current_ratio"] == pytest.approx(2.0)
    assert ratios["quick_ratio"] == pytest.approx(1.6)
    assert ratios["return_on_assets"] == pytest.approx(0.075)
    assert result["cash_flow"]["capital_expenditure"] == pytest.approx(60.0)
    assert result["cash_flow"]["free_cash_flow"] == pytest.approx(120.0)
    assert result["financial_position"]["working_capital"] == pytest.approx(250.0)
    assert result["source_metadata"] == SOURCE_METADATA
    assert result["provenance"]["source_metadata_supplied"] is True
    assert result["provenance"]["unit_conversion_performed"] is False
    assert result["provenance"]["currency_conversion_performed"] is False
    assert result["provenance"]["period_conversion_performed"] is False
    assert len(result["provenance"]["fingerprint"]) == 64


def test_integrated_financial_analysis_leaves_unavailable_ratios_null():
    result = phase_046_integrated_financial_analysis(
        "IRO1TEST", "1402/12", {"revenue": 1000}, SOURCE_METADATA
    )

    assert result["ratios"]["gross_margin"] is None
    assert result["ratios"]["net_margin"] is None
    # nothing is imputed: an absent input never becomes a number
    assert result["cash_flow"]["operating_cash_flow"] is None


@pytest.mark.parametrize(
    "args",
    [
        ("", "1402/12", BASE_STATEMENTS, None),
        ("IRO1TEST", "", BASE_STATEMENTS, None),
        ("IRO1TEST", "1402/12", "not-a-dict", None),
        ("IRO1TEST", "1402/12", {"revenue": True}, None),
        ("IRO1TEST", "1402/12", {"revenue": "abc"}, None),
        ("IRO1TEST", "1402/12", {"revenue": float("inf")}, None),
    ],
)
def test_integrated_financial_analysis_rejects_bad_input(args):
    with pytest.raises((TypeError, ValueError)):
        phase_046_integrated_financial_analysis(*args)


def test_reconciliation_passes_a_balanced_balance_sheet():
    result = phase_047_financial_statement_reconciliation(
        "IRO1TEST",
        "1402/12",
        {
            "income_statement": {"revenue": 1000, "cost_of_sales": 600, "gross_profit": 400},
            "balance_sheet": {"total_assets": 2000, "total_liabilities": 900, "total_equity": 1100},
        },
        source_metadata=SOURCE_METADATA,
    )

    checks = {check["check_id"]: check for check in result["checks"]}
    assert checks["BS_001"]["status"] == "pass"
    assert checks["IS_001"]["status"] == "pass"
    assert result["summary"]["overall_status"] == "pass"
    assert result["summary"]["mismatch"] == 0
    assert result["provenance"]["source_metadata"] == SOURCE_METADATA


def test_reconciliation_flags_a_mismatch_without_correcting_it():
    result = phase_047_financial_statement_reconciliation(
        "IRO1TEST",
        "1402/12",
        {"income_statement": {"revenue": 1000, "cost_of_sales": 600, "gross_profit": 300}},
    )

    check = result["checks"][0]
    assert check["status"] == "mismatch"
    assert check["difference"] == pytest.approx(-100.0)
    assert check["left_value"] == pytest.approx(300.0)  # supplied value is not rewritten
    assert result["summary"]["overall_status"] == "mismatch"


def test_reconciliation_reports_insufficient_data_for_flat_input():
    # this function reads statement sections only; it must say so instead of guessing
    result = phase_047_financial_statement_reconciliation(
        "IRO1TEST", "1402/12", {"revenue": 1000, "gross_profit": 400}
    )

    assert result["checks"] == []
    assert result["summary"]["overall_status"] == "insufficient_data"


def test_reconciliation_rejects_bad_input():
    with pytest.raises((TypeError, ValueError)):
        phase_047_financial_statement_reconciliation("", "1402/12", {})
    with pytest.raises((TypeError, ValueError)):
        phase_047_financial_statement_reconciliation("IRO1TEST", "", {})
    with pytest.raises((TypeError, ValueError)):
        phase_047_financial_statement_reconciliation("IRO1TEST", "1402/12", "not-a-dict")


PERIODS_FLAT = [
    {"period": "1401/12", "revenue": 900, "net_income": 90, "operating_cash_flow": 80,
     "total_assets": 1900, "accounts_receivable": 150, "inventory": 90},
    {"period": "1402/12", "revenue": 1000, "net_income": 100, "operating_cash_flow": 70,
     "total_assets": 2000, "accounts_receivable": 260, "inventory": 170},
]


def test_earnings_quality_reads_flat_statement_keys():
    result = phase_048_earnings_quality_analysis("IRO1TEST", PERIODS_FLAT, SOURCE_METADATA)

    second = result["periods"][1]
    assert second["revenue"] == pytest.approx(1000.0)
    assert second["net_income"] == pytest.approx(100.0)
    assert second["accruals"] == pytest.approx(30.0)
    assert second["accrual_ratio"] == pytest.approx(30 / 2000)
    assert result["summary"]["status"] == "review_required"
    codes = {warning["code"] for warning in result["warnings"]}
    assert "RECEIVABLES_GROWTH_EXCEEDS_REVENUE" in codes
    assert "INVENTORY_GROWTH_EXCEEDS_REVENUE" in codes
    # accrual ratio here is 30/2000 = 0.015, below the 0.10 review threshold
    assert "HIGH_POSITIVE_ACCRUAL_RATIO" not in codes
    assert all(warning["status"] == "review_required" for warning in result["warnings"])
    assert result["provenance"]["source_metadata"] == SOURCE_METADATA


def test_earnings_quality_warns_on_high_positive_accruals():
    periods = [
        {"period": "1401/12", "revenue": 1000, "net_income": 100, "operating_cash_flow": 100,
         "total_assets": 2000},
        {"period": "1402/12", "revenue": 1000, "net_income": 500, "operating_cash_flow": 200,
         "total_assets": 2000},
    ]

    result = phase_048_earnings_quality_analysis("IRO1TEST", periods, SOURCE_METADATA)

    warnings = {warning["code"]: warning for warning in result["warnings"]}
    assert "HIGH_POSITIVE_ACCRUAL_RATIO" in warnings
    assert warnings["HIGH_POSITIVE_ACCRUAL_RATIO"]["observed_value"] == pytest.approx(0.15)
    assert warnings["HIGH_POSITIVE_ACCRUAL_RATIO"]["threshold"] == pytest.approx(0.10)


def test_earnings_quality_still_reads_statement_sections():
    sectioned = [
        {
            "period": "1401/12",
            "income_statement": {"revenue": 900, "net_income": 90},
            "balance_sheet": {"total_assets": 1900},
            "cash_flow_statement": {"operating_cash_flow": 80},
        },
        {
            "period": "1402/12",
            "income_statement": {"revenue": 1080, "net_income": 90},
            "balance_sheet": {"total_assets": 2000},
            "cash_flow_statement": {"operating_cash_flow": 80},
        },
    ]

    result = phase_048_earnings_quality_analysis("IRO1TEST", sectioned, SOURCE_METADATA)

    assert result["periods"][1]["revenue"] == pytest.approx(1080.0)
    assert result["comparisons"][0]["revenue_growth"] == pytest.approx(0.2)
    assert result["summary"]["status"] == "analyzed"


def test_earnings_quality_reports_insufficient_data_instead_of_analyzed():
    result = phase_048_earnings_quality_analysis(
        "IRO1TEST", [{"period": "1401/12"}, {"period": "1402/12"}], SOURCE_METADATA
    )

    assert result["periods"][0]["revenue"] is None
    assert result["summary"]["status"] == "insufficient_data"
    assert result["summary"]["warning_count"] == 0


def test_earnings_quality_never_reports_a_non_finite_number():
    result = phase_048_earnings_quality_analysis("IRO1TEST", PERIODS_FLAT, SOURCE_METADATA)

    for _key, item in _walk(result):
        if isinstance(item, float):
            assert math.isfinite(item)


def test_earnings_quality_rejects_bad_input():
    with pytest.raises(ValueError):
        phase_048_earnings_quality_analysis("", PERIODS_FLAT)
    with pytest.raises(TypeError):
        phase_048_earnings_quality_analysis("IRO1TEST", "not-a-list")
    with pytest.raises(ValueError):
        phase_048_earnings_quality_analysis("IRO1TEST", [{"revenue": 1}])
    with pytest.raises(ValueError):
        phase_048_earnings_quality_analysis("IRO1TEST", PERIODS_FLAT, None, True, 0.1)
    with pytest.raises(ValueError):
        phase_048_earnings_quality_analysis("IRO1TEST", PERIODS_FLAT, None, -0.1, 0.1)
    with pytest.raises(ValueError):
        phase_048_earnings_quality_analysis(
            "IRO1TEST", [{"period": "1401/12", "revenue": float("inf")}]
        )


def test_operating_scenarios_project_only_supplied_assumptions():
    result = phase_049_operating_scenario_analysis(
        "IRO1TEST",
        "1402/12",
        {
            "revenue": 1000,
            "cost_of_sales": 600,
            "operating_expenses": 150,
            "depreciation_amortization": 50,
            "interest_expense": 20,
            "tax_rate": 0.25,
        },
        {
            "base": {
                "revenue_growth": 0.0,
                "cost_of_sales_growth": 0.0,
                "operating_expenses_growth": 0.0,
                "depreciation_amortization_growth": 0.0,
                "interest_expense_growth": 0.0,
            },
            "stress": {
                "revenue_growth": -0.2,
                "cost_of_sales_growth": 0.1,
                "operating_expenses_growth": 0.05,
                "depreciation_amortization_growth": 0.0,
                "interest_expense_growth": 0.5,
            },
        },
        SOURCE_METADATA,
    )

    base = result["scenarios"]["base"]
    assert base["projected_financials"]["revenue"] == pytest.approx(1000.0)
    assert base["projected_financials"]["gross_profit"] == pytest.approx(400.0)
    assert base["projected_financials"]["operating_profit"] == pytest.approx(250.0)
    assert base["projected_financials"]["ebitda"] == pytest.approx(300.0)
    assert base["projected_financials"]["pretax_profit"] == pytest.approx(230.0)
    assert base["projected_financials"]["tax_expense"] == pytest.approx(57.5)
    assert base["projected_financials"]["net_income"] == pytest.approx(172.5)
    assert base["margins"]["net_margin"] == pytest.approx(172.5 / 1000)

    stress = result["scenarios"]["stress"]["projected_financials"]
    assert stress["revenue"] == pytest.approx(800.0)
    assert stress["cost_of_sales"] == pytest.approx(660.0)
    assert stress["interest_expense"] == pytest.approx(30.0)
    assert result["scenario_count"] == 2
    assert result["provenance"]["source_metadata"] == SOURCE_METADATA
    assert result["provenance"]["assumptions_generated"] is False


def test_operating_scenarios_leave_missing_assumptions_null():
    result = phase_049_operating_scenario_analysis(
        "IRO1TEST",
        "1402/12",
        {"revenue": 1000, "cost_of_sales": 600},
        {"base": {"revenue_growth": 0.1}},
    )

    projected = result["scenarios"]["base"]["projected_financials"]
    assert projected["revenue"] == pytest.approx(1100.0)
    assert projected["cost_of_sales"] is None
    assert projected["net_income"] is None


def test_operating_scenarios_reject_bad_input():
    with pytest.raises(ValueError):
        phase_049_operating_scenario_analysis("", "1402/12", {"revenue": 1}, {"a": {}})
    with pytest.raises(ValueError):
        phase_049_operating_scenario_analysis("I", "", {"revenue": 1}, {"a": {}})
    with pytest.raises(TypeError):
        phase_049_operating_scenario_analysis("I", "1402/12", "bad", {"a": {}})
    with pytest.raises(ValueError):
        phase_049_operating_scenario_analysis("I", "1402/12", {"revenue": 1}, {})
    with pytest.raises(ValueError):
        phase_049_operating_scenario_analysis("I", "1402/12", {"revenue": -1}, {"a": {"revenue_growth": 0}})
    with pytest.raises(ValueError):
        phase_049_operating_scenario_analysis(
            "I", "1402/12", {"revenue": 1, "tax_rate": 1.5}, {"a": {"revenue_growth": 0}}
        )
    with pytest.raises(ValueError):
        phase_049_operating_scenario_analysis(
            "I", "1402/12", {"revenue": 1}, {"a": {"unknown_assumption": 1}}
        )
    with pytest.raises(ValueError):
        phase_049_operating_scenario_analysis("I", "1402/12", {"revenue": 1}, {"a": {}})


def test_mapping_error_type_is_raised_for_bad_rows():
    assert map_statement_rows([{"label": "Revenue ", "value": "10"}]) is not None
    with pytest.raises(MappingInputError):
        map_statement_rows("not-a-list")
    with pytest.raises(MappingInputError):
        map_statement_rows(["not-a-dict"])
    with pytest.raises(MappingInputError):
        map_statement_rows([{"value": 10}])


def test_statement_pipeline_error_type_is_raised_for_bad_files(tmp_path):
    with pytest.raises(StatementExtractionError):
        extract_statement_file(tmp_path / "missing.pdf", document_id="DOC-1")
    unsupported = tmp_path / "statement.txt"
    unsupported.write_text("x", encoding="utf-8")
    with pytest.raises(StatementExtractionError):
        extract_statement_file(unsupported, document_id="DOC-1")
    with pytest.raises(StatementExtractionError):
        extract_statement_file(tmp_path / "missing.json", document_id="DOC-1", max_rows=0)
