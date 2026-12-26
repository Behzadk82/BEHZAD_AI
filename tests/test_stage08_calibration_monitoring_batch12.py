import pytest

from src.ai_ecosystem.calibration import (
    evaluate_estimator_probabilities, probability_calibration, threshold_diagnostics,
)
from src.ai_ecosystem.model_monitoring import (
    PersistentModelMonitoring, assess_feature_drift,
)
from src.ai_ecosystem.workflows import aggregate_walk_forward_metrics


def test_probability_calibration_reports_brier_and_reliability():
    result = probability_calibration(
        [0, 1, 1, 0], [0.1, 0.8, 0.6, 0.4], bins=4
    )
    assert result["sample_count"] == 4
    assert result["brier_score"] == pytest.approx(0.0925)
    assert 0 <= result["expected_calibration_error"] <= 1
    assert sum(item["count"] for item in result["reliability_bins"]) == 4


def test_calibration_rejects_bad_probabilities_and_labels():
    with pytest.raises(ValueError):
        probability_calibration([0, 1], [0.2, 1.2])
    with pytest.raises(ValueError):
        probability_calibration([0, 2], [0.2, 0.8])
    with pytest.raises(ValueError):
        probability_calibration([0, 1], [0.2, float("nan")])


def test_threshold_diagnostics_never_selects_cutoff_automatically():
    result = threshold_diagnostics([0, 1, 1, 0], [0.1, 0.8, 0.6, 0.4], thresholds=[0.5, 0.7])
    assert result["threshold_selection"] == "operator_supplied_no_automatic_optimization"
    assert result["thresholds"][0]["true_positive"] == 2
    assert result["thresholds"][1]["true_positive"] == 1


def test_walk_forward_fold_aggregation_keeps_dispersion():
    result = aggregate_walk_forward_metrics({
        "method": "expanding_walk_forward",
        "folds": [
            {"metrics": {"rmse": 1.0, "mae": 0.5}},
            {"metrics": {"rmse": 2.0, "mae": 1.0}},
        ],
    })
    assert result["metrics"]["rmse"]["mean"] == pytest.approx(1.5)
    assert result["metrics"]["rmse"]["population_std"] == pytest.approx(0.5)
    assert result["promotion_decision"] == "not_decided_by_aggregate"


def test_feature_drift_assessment_and_persistence():
    reference = {"close_return": [0.0, 0.1, -0.1, 0.05], "volume": [10, 11, 9, 10]}
    current = {"close_return": [0.0, 0.1, -0.1, 0.05], "volume": [10, 11, 9, 10]}
    result = assess_feature_drift(reference, current)
    assert result["status"] in {"normal", "warning", "critical"}
    assert result["feature_count"] == 2

    class Service:
        def __init__(self):
            self.saved = None
        def save(self, *args):
            self.saved = args
            return {"saved": True}

    class Integration:
        def __init__(self):
            self.service = Service()

    integration = Integration()
    saved = PersistentModelMonitoring(integration).assess_and_record(
        "demo", reference, current,
        observed_at="2026-12-25T10:00:00+03:30",
        source_ids=["provider-a"], run_id="run-1",
    )
    assert saved["registry"]["saved"] is True
    assert saved["monitoring"]["observed_at"] == "2026-12-25T06:30:00+00:00"


def test_feature_drift_rejects_mismatched_names_and_naive_time():
    with pytest.raises(ValueError):
        assess_feature_drift({"a": [1, 2]}, {"b": [1, 2]})

    class Service:
        def save(self, *args):
            return {}
    class Integration:
        service = Service()
    with pytest.raises(ValueError):
        PersistentModelMonitoring(Integration()).assess_and_record(
            "demo", {"a": [1, 2]}, {"a": [1, 2]}, observed_at="2026-12-25T10:00:00"
        )



def test_estimator_calibration_requires_real_predict_proba_contract():
    class Classifier:
        classes_ = [0, 1]
        def predict_proba(self, rows):
            return [[0.8, 0.2], [0.1, 0.9], [0.3, 0.7], [0.6, 0.4]]

    result = evaluate_estimator_probabilities(
        Classifier(), [[1], [2], [3], [4]], [0, 1, 1, 0],
        thresholds=[0.5],
    )
    assert result["probability_source"] == "estimator.predict_proba"
    assert result["calibration"]["sample_count"] == 4
    assert result["automatic_threshold_selection"] is False

    class ScoreOnly:
        def decision_function(self, rows):
            return [0.1, 0.9]
    with pytest.raises(ValueError, match="predict_proba"):
        evaluate_estimator_probabilities(ScoreOnly(), [[1], [2]], [0, 1])
