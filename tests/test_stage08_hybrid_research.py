from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.ai_ecosystem.datasets import build_hybrid_market_fundamental_dataset
from src.ai_ecosystem.research_pipeline import train_hybrid_market_fundamental_research
from src.ai_ecosystem.explainability import summarize_feature_importance
from src.reporting.research_bundle import build_integrated_research_report


class MeanRegressor:
    def fit(self, X, y):
        self.mean = sum(y) / len(y)
        return self

    def predict(self, X):
        return [self.mean for _ in X]


class ImportanceEstimator:
    feature_importances_ = [0.2, 0.8]


def make_bars(count=48):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    rows = []
    for index in range(count):
        close = 100.0 + index * 0.8 + (index % 3) * 0.1
        rows.append({
            "instrument_id": "HYBRID-INS-1",
            "source_id": "market-fixture",
            "price_basis": "unadjusted",
            "observed_at": (start + timedelta(days=index)).isoformat(),
            "open": close * 0.999,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": 1000.0 + index * 10,
        })
    return rows


def make_financial_records():
    base = {
        "instrument_id": "HYBRID-INS-1",
        "source_id": "codal-fixture",
        "source_document_id": "doc-financial-1",
        "source_row_id": "row-revenue-1",
        "concept": "revenue",
        "value": 2.5,
        "currency": "IRR",
        "unit": "currency",
        "scale": 1_000_000,
        "frequency": "quarterly",
        "period_start": "2025-07-01",
        "period_end": "2025-09-30",
        "published_at": "2025-10-10T10:00:00+00:00",
        "received_at": "2025-10-10T10:05:00+00:00",
        "adjustment_status": "reported",
    }
    net_income = {
        **base,
        "source_document_id": "doc-financial-2",
        "source_row_id": "row-income-1",
        "concept": "net_income",
        "value": 0.4,
    }
    restated = {
        **base,
        "source_document_id": "doc-financial-3",
        "source_row_id": "row-revenue-restated",
        "value": 3.0,
        "published_at": "2026-02-01T10:00:00+00:00",
        "received_at": "2026-02-01T10:05:00+00:00",
        "adjustment_status": "restated",
    }
    return [base, net_income, restated]


def test_hybrid_dataset_uses_only_fundamentals_available_at_each_market_time():
    result = build_hybrid_market_fundamental_dataset(
        make_bars(),
        make_financial_records(),
        horizon=3,
        windows=(3, 5),
    )
    assert result["point_in_time_guard"] is True
    assert result["future_data_in_features"] is False
    assert result["sample_count"] >= 5
    assert result["sample_count"] == len(result["X"]) == len(result["y"])
    assert result["fundamental_feature_names"]
    assert all(name.startswith("fundamental::") for name in result["feature_names"] if name.startswith("fundamental::"))
    revenue_key = next(name for name in result["fundamental_feature_names"] if name.startswith("revenue"))
    revenue_column = result["feature_names"].index(f"fundamental::{revenue_key}")
    values = [row[revenue_column] for row in result["X"]]
    assert values[0] == 2_500_000
    assert values[-1] == 3_000_000
    assert result["source_document_ids"] == ["doc-financial-1", "doc-financial-2", "doc-financial-3"]
    assert result["missing_fundamental_policy"] == "intersection_only_no_imputation_no_backfill"


def test_hybrid_dataset_rejects_missing_point_in_time_fundamentals():
    future_only = make_financial_records()[0]
    future_only["published_at"] = "2027-01-01T00:00:00+00:00"
    future_only["received_at"] = "2027-01-01T00:05:00+00:00"
    with pytest.raises(ValueError, match="not enough market samples"):
        build_hybrid_market_fundamental_dataset(
            make_bars(), [future_only], horizon=2, windows=(3, 5)
        )


def test_hybrid_research_training_keeps_purge_and_feature_importance_explicit():
    result = train_hybrid_market_fundamental_research(
        MeanRegressor(),
        make_bars(),
        make_financial_records(),
        horizon=3,
        windows=(3, 5),
        model_name="hybrid-test",
        model_version="0.1.0",
    )
    assert result["evaluation_scope"] == "out_of_sample_chronological_holdout"
    assert result["split"]["gap"] == 3
    assert result["acceptance"]["point_in_time_guard"] is True
    assert result["dataset"]["point_in_time_guard"] is True
    assert result["dataset"]["fundamental_feature_names"]
    assert result["feature_importance"]["status"] == "unavailable"


def test_global_feature_importance_is_normalized_and_non_causal():
    result = summarize_feature_importance(
        ImportanceEstimator(), ["close", "volume"]
    )
    assert result["status"] == "available"
    assert result["method"] == "estimator_feature_importances"
    assert sum(item["normalized_importance"] for item in result["features"]) == pytest.approx(1.0)
    assert result["concentration_hhi"] == pytest.approx(0.68)
    assert "not causal" in result["interpretation"]


def test_feature_importance_rejects_invalid_top_n():
    with pytest.raises(ValueError, match="top_n"):
        summarize_feature_importance(ImportanceEstimator(), ["close", "volume"], top_n=True)


def test_integrated_report_includes_non_causal_model_explainability():
    explanation = summarize_feature_importance(
        ImportanceEstimator(), ["close", "volume"]
    )
    result = build_integrated_research_report(
        instrument_id="HYBRID-INS-1",
        as_of="2026-03-01T00:00:00Z",
        title="Hybrid research result",
        model_evaluation={
            "instrument_id": "HYBRID-INS-1",
            "evaluation_scope": "out_of_sample_chronological_holdout",
            "split": {"leakage_guard": True},
        },
        model_explainability=explanation,
    )
    assert result["report"]["sections"]["model_explainability"]["status"] == "available"
    assert result["report"]["metadata"]["component_count"] == 5
    assert "not causal" in result["report"]["sections"]["model_explainability"]["payload"]["interpretation"]
