from __future__ import annotations

import math
import pytest

from src.ai_ecosystem.features.selection import (
    correlation_prune,
    model_feature_importance,
    variance_filter,
)
from src.ai_ecosystem.modeling import dataset_fingerprint, model_card
from src.ai_ecosystem.evaluation.regimes import classify_regimes


class ImportanceEstimator:
    feature_importances_ = [0.2, 0.8]


class CoefficientEstimator:
    coef_ = [[-1.0, 2.0], [3.0, -4.0]]


def test_feature_screening_rejects_boolean_and_nonfinite_matrix_values():
    with pytest.raises(ValueError, match="boolean"):
        variance_filter([[1, True], [2, 3]])
    with pytest.raises(ValueError, match="strings"):
        variance_filter(["12", "34"])
    with pytest.raises(ValueError, match="non-finite"):
        correlation_prune([[1, 2], [2, math.inf]])


def test_feature_screening_thresholds_are_strict():
    with pytest.raises(ValueError, match="threshold"):
        variance_filter([[1], [2]], threshold=True)
    with pytest.raises(ValueError, match="threshold"):
        correlation_prune([[1], [2]], threshold=float("nan"))


def test_feature_importance_validates_values_and_feature_identity():
    assert model_feature_importance(ImportanceEstimator(), ["close", "volume"]) == [
        {"feature": "volume", "importance": 0.8},
        {"feature": "close", "importance": 0.2},
    ]
    assert model_feature_importance(CoefficientEstimator(), ["a", "b"])[0]["importance"] == 3.0
    bad = type("Bad", (), {"feature_importances_": [True]})()
    with pytest.raises(ValueError, match="boolean"):
        model_feature_importance(bad)
    bad_coefficients = type("BadCoefficients", (), {"coef_": [True, 1.0]})()
    with pytest.raises(ValueError, match="boolean"):
        model_feature_importance(bad_coefficients)
    with pytest.raises(ValueError, match="unique"):
        model_feature_importance(ImportanceEstimator(), ["close", "close"])
    with pytest.raises(ValueError, match="list or tuple"):
        model_feature_importance(ImportanceEstimator(), "close volume")


def test_dataset_fingerprint_is_deterministic_and_rejects_nonfinite_values():
    first = dataset_fingerprint([[1.0, 2.0]], [{"target": 3.0, "label": "up"}])
    second = dataset_fingerprint([[1.0, 2.0]], [{"label": "up", "target": 3.0}])
    assert first == second
    assert len(first) == 64
    with pytest.raises(ValueError, match="non-finite"):
        dataset_fingerprint([[float("nan")]], [1])
    with pytest.raises(ValueError, match="boolean"):
        dataset_fingerprint([[True]], [1])
    with pytest.raises(ValueError, match="same number"):
        dataset_fingerprint([[1.0], [2.0]], [1])
    with pytest.raises(ValueError, match="label sequence"):
        dataset_fingerprint([[1.0]], "label")


def test_model_card_requires_explicit_valid_metadata():
    card = model_card(
        model_name="baseline",
        model_version="1.0.0",
        task="regression",
        feature_names=["close", "volume"],
        parameters={"window": 20},
        dataset_hash="a" * 64,
        random_seed=7,
        limitations=["research-only"],
    )
    assert card["feature_names"] == ["close", "volume"]
    with pytest.raises(ValueError, match="unique"):
        model_card(
            model_name="baseline", model_version="1", task="regression",
            feature_names=["close", "close"], parameters={},
            dataset_hash="a" * 64,
        )
    with pytest.raises(ValueError, match="random_seed"):
        model_card(
            model_name="baseline", model_version="1", task="regression",
            feature_names=["close"], parameters={}, dataset_hash="a" * 64,
            random_seed=True,
        )
    with pytest.raises(ValueError, match="non-finite"):
        model_card(
            model_name="baseline", model_version="1", task="regression",
            feature_names=["close"], parameters={"x": float("inf")},
            dataset_hash="a" * 64,
        )


def test_regime_classifier_rejects_boolean_and_invalid_thresholds():
    with pytest.raises(ValueError, match="boolean"):
        classify_regimes([0.1, True, 0.2], window=2)
    with pytest.raises(ValueError, match="window"):
        classify_regimes([0.1, 0.2], window=True)
    with pytest.raises(ValueError, match="trend_threshold"):
        classify_regimes([0.1, 0.2], window=2, trend_threshold=float("nan"))
    result = classify_regimes([0.01, 0.02, -0.01, 0.03], window=2,
                              volatility_threshold=0.1)
    assert len(result) == 3
    assert all(item["method"] == "rolling_mean_volatility_rule" for item in result)
