from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.ai_ecosystem.datasets import build_forward_return_dataset
from src.ai_ecosystem.features.engineering import engineer_ohlcv_features
from src.ai_ecosystem.research_pipeline import train_forward_return_research
from src.ai_ecosystem.serving.registry import InMemoryModelRegistry
from src.ai_ecosystem.serving.prediction import ModelPredictionService


class MeanRegressor:
    def fit(self, X, y):
        self.mean = sum(y) / len(y)
        return self

    def predict(self, X):
        return [self.mean for _ in X]


def make_bars(count=48):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    rows = []
    for index in range(count):
        close = 100.0 + index * 0.8 + (index % 3) * 0.1
        rows.append({
            "instrument_id": "TEST-INSTRUMENT-01",
            "source_id": "test-fixture-source",
            "price_basis": "unadjusted",
            "observed_at": (start + timedelta(days=index)).isoformat(),
            "open": close * 0.999,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": 1000.0 + index * 10.0,
        })
    return rows


def test_causal_feature_engineering_preserves_source_and_feature_order():
    result = engineer_ohlcv_features(make_bars(), windows=(3, 5))
    assert result["causal_features"] is True
    assert result["future_data_in_features"] is False
    assert result["instrument_id"] == "TEST-INSTRUMENT-01"
    assert result["source_ids"] == ["test-fixture-source"]
    assert result["feature_names"][0] == "return_1"
    assert len(result["X"]) == len(result["observed_at"])
    assert all(len(row) == len(result["feature_names"]) for row in result["X"])


def test_feature_engineering_rejects_bad_provenance_time_and_ohlc():
    bars = make_bars()
    bars[0]["source_id"] = ""
    with pytest.raises(ValueError, match="source_id"):
        engineer_ohlcv_features(bars, windows=(3,))
    bars = make_bars()
    bars[1]["observed_at"] = bars[0]["observed_at"]
    with pytest.raises(ValueError, match="chronological"):
        engineer_ohlcv_features(bars, windows=(3,))
    bars = make_bars()
    bars[4]["high"] = bars[4]["low"] - 1
    with pytest.raises(ValueError, match="high"):
        engineer_ohlcv_features(bars, windows=(3,))


def test_forward_dataset_aligns_target_horizon_without_feature_leakage():
    result = build_forward_return_dataset(make_bars(), horizon=3, windows=(3, 5))
    assert result["target_horizon_bars"] == 3
    assert result["future_data_in_features"] is False
    assert result["causal_features"] is True
    assert result["sample_count"] == len(result["X"]) == len(result["y"])
    assert len(result["target_times"]) == result["sample_count"]
    assert result["target_alignment"][0]["target_row_index"] - result["target_alignment"][0]["source_row_index"] == 3
    assert len(result["dataset_hash"]) == 64


def test_forward_dataset_rejects_boolean_horizon_and_insufficient_history():
    with pytest.raises(ValueError, match="horizon"):
        build_forward_return_dataset(make_bars(), horizon=True, windows=(3,))
    with pytest.raises(ValueError, match="not enough samples"):
        build_forward_return_dataset(make_bars(8), horizon=3, windows=(5,))


def test_research_pipeline_purges_at_least_the_target_horizon():
    result = train_forward_return_research(
        MeanRegressor(),
        make_bars(),
        horizon=3,
        windows=(3, 5),
        test_fraction=0.2,
        gap=0,
        model_name="test-research-model",
        model_version="0.1.0",
        random_seed=11,
    )
    assert result["status"] == "evaluated_on_chronological_holdout"
    assert result["evaluation_scope"] == "out_of_sample_chronological_holdout"
    assert result["split"]["gap"] == 3
    assert len(result["split"]["gap_indices"]) >= 3
    assert result["acceptance"]["model_promotion"] == "not_performed"
    assert result["acceptance"]["order_execution"] == "not_supported"
    assert result["model_card"]["dataset_hash"] == result["dataset"]["dataset_hash"]


def test_registry_requires_oos_gate_and_prediction_uses_exact_feature_schema():
    pipeline = train_forward_return_research(
        MeanRegressor(), make_bars(), horizon=2, windows=(3, 5),
        model_name="registry-test", model_version="1.0.0",
    )
    model = MeanRegressor()
    model.fit([[1.0]], [0.01])
    registry = InMemoryModelRegistry()
    evaluation = {
        "evaluation_scope": pipeline["evaluation_scope"],
        "leakage_guard": pipeline["split"]["leakage_guard"],
        "sample_count": len(pipeline["predictions"]),
        "metrics": pipeline["metrics"],
    }
    assert registry.register_candidate(
        "research-model-1",
        model,
        model_card=pipeline["model_card"],
        evaluation=evaluation,
    )["status"] == "candidate"
    with pytest.raises(PermissionError):
        registry.promote("research-model-1")
    with pytest.raises(PermissionError):
        ModelPredictionService(registry).predict(
            "research-model-1",
            {name: 1.0 for name in pipeline["model_card"]["feature_names"]},
        )
    registry.promote("research-model-1", approved=True)
    service = ModelPredictionService(registry)
    prediction = service.predict(
        "research-model-1",
        {name: 1.0 for name in pipeline["model_card"]["feature_names"]},
    )
    assert prediction["execution_scope"] == "research_only"
    assert prediction["order_submission"] is False
    with pytest.raises(ValueError, match="schema mismatch"):
        service.predict("research-model-1", {"unexpected": 1.0})
    with pytest.raises(ValueError, match="boolean"):
        service.predict(
            "research-model-1",
            {name: True for name in pipeline["model_card"]["feature_names"]},
        )
