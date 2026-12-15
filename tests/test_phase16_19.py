import pytest
from src.behavioral_finance.engine import behavioral_report, assess_biases
from src.backtest.engine import run_backtest, walk_forward_splits, performance_metrics, benchmark_comparison
from src.analyst_knowledge.engine import knowledge_catalog, assess_knowledge
from src.reporting.engine import build_report, validate_report

def test_behavioral_catalog_and_report():
    assert len(behavioral_report({"16.1": 0.8})["items"]) == 10

def test_behavioral_invalid_score():
    with pytest.raises(ValueError):
        assess_biases({"16.1": 1.5})

def test_backtest_cost_and_timing():
    result = run_backtest([100, 110, 100], [1, 0, 0], fee_bps=10)
    assert result["observations"] == 2
    assert result["total_turnover"] == 2
    assert "price[i]" in result["signal_timing"]

def test_walk_forward():
    result = walk_forward_splits(20, 10, 4, 2)
    assert result[0] == {"train": (0, 10), "test": (10, 14)}
    assert len(result) == 4

def test_metrics():
    assert performance_metrics([0.1, -0.05, 0.02])["observations"] == 3
    assert benchmark_comparison([0.02, 0.01], [0.01, 0.01])["strategy_total_return"] > 0

def test_knowledge_catalog():
    assert knowledge_catalog()["competency_count"] == 20
    assert assess_knowledge({"شناخت تابلوخوانی": 0.8})["18.1"]["شناخت تابلوخوانی"]["score"] == 0.8

def test_reporting():
    report = build_report("19.2.6", "Risk report", {"summary": {"VaR": None}})
    assert validate_report(report)["valid"]

def test_reporting_unknown_type():
    with pytest.raises(ValueError):
        build_report("UNKNOWN", "x", {})
