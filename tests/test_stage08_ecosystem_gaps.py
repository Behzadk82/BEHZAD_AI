"""Stage 08 AI/ML ecosystem gaps: capability map, runtime planning, feature
selection, walk-forward evaluation and the optional-dependency boundaries.

The following public entry points had no test reference at all: `capability_map`,
`get_capability`, `runtime_report`, `variance_scores`, `load_inventory`,
`component_install_plan`, `walk_forward_evaluate`, `available_estimators`,
`create_estimator`, `build_torch_model`, `make_environment`, `create_agent`,
`fit_flaml`, `fit_autogluon`, `explain_with_shap`, `explain_with_lime`, plus the
`DatasetAcceptanceError` and `ModelMonitoringError` contract types.

The tests never install anything: optional frameworks are checked only through
their documented fail-closed behaviour, and every one of them must refuse to
pretend a result exists.
"""

from __future__ import annotations

import importlib.util
import math

import pytest

from src.ai_ecosystem import capabilities, workflows
from src.ai_ecosystem.catalog import (
    all_components,
    get_component,
    roadmap_coverage,
    runtime_report,
)
from src.ai_ecosystem.data_acceptance import DatasetAcceptanceError
from src.ai_ecosystem.features.selection import variance_filter, variance_scores
from src.ai_ecosystem.installation import component_install_plan, load_inventory, summarize
from src.ai_ecosystem.integrations.automl import fit_autogluon, fit_flaml
from src.ai_ecosystem.integrations.explainability import explain_with_lime, explain_with_shap
from src.ai_ecosystem.model_monitoring import ModelMonitoringError
from src.ai_ecosystem.models.classical import available_estimators, create_estimator
from src.ai_ecosystem.models.deep_learning import build_torch_model
from src.ai_ecosystem.models.reinforcement import create_agent, make_environment


def _installed(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def test_capability_map_matches_roadmap_coverage_and_is_a_copy():
    mapped = capabilities.capability_map()

    assert mapped
    assert mapped == roadmap_coverage()
    mapped[0]["item"] = -1
    assert capabilities.capability_map()[0]["item"] != -1


def test_get_capability_returns_the_requested_roadmap_item():
    first = capabilities.capability_map()[0]

    assert capabilities.get_capability(first["item"]) == first
    with pytest.raises(KeyError):
        capabilities.get_capability(-999)


def test_runtime_report_does_not_claim_accelerator_detection():
    report = runtime_report()

    assert report["python"]
    assert report["implementation"]
    assert report["system"]
    assert report["cuda_detected"] is None
    assert report["cuda_detection_state"] == "not_probed"
    assert "infrastructure" in report["cuda_detection_note"]


def test_load_inventory_matches_the_catalog():
    inventory = load_inventory()

    assert len(inventory["entries"]) == len(all_components())
    assert inventory["categories"]

    summary = summarize(inventory)
    assert summary["components"] == len(inventory["entries"])
    assert summary["installation_claims"] == 0
    assert summary["validation_state"] == "deferred_until_post_implementation_phase"
    assert sum(summary["by_artifact_kind"].values()) == summary["components"]


def test_component_install_plan_never_plans_an_automatic_install():
    component = next(
        item for item in all_components() if item.get("runtime_profiles")
    )
    chosen_profile = sorted(component["runtime_profiles"])[0]

    plan = component_install_plan(component["id"], chosen_profile)

    assert plan["component_id"] == component["id"]
    assert plan["profile"] == chosen_profile
    assert plan["automatic_install"] is False
    assert plan["profile_policy"]["automatic_install"] is False
    assert plan["profile_policy"]["requires_operator_review"] is True
    assert plan["component_profile_status"] == component["runtime_profiles"][chosen_profile]


def test_component_install_plan_rejects_unknown_inputs():
    with pytest.raises(KeyError):
        component_install_plan("no-such-component-id", "minimal")
    with pytest.raises(ValueError):
        component_install_plan(all_components()[0]["id"], "no-such-profile")


def test_variance_scores_computes_population_variance_per_column():
    scores = variance_scores([[1, 10], [2, 10], [3, 10], [4, 10]])

    assert scores[0] == pytest.approx(1.25)
    assert scores[1] == pytest.approx(0.0)
    assert len(scores) == 2


def test_variance_filter_uses_the_same_scores():
    rows = [[1, 10, 5], [2, 10, 7], [3, 10, 6]]

    result = variance_filter(rows, threshold=0.1)

    assert result["scores"] == variance_scores(rows)
    assert result["selected_indices"] == [0, 2]
    assert result["X_selected"] == [[1, 5], [2, 7], [3, 6]]
    assert result["threshold"] == pytest.approx(0.1)


def test_variance_scores_rejects_ragged_and_non_numeric_input():
    with pytest.raises(ValueError):
        variance_scores([[1, 2], [3]])
    with pytest.raises(ValueError):
        variance_scores([["a", "b"]])
    with pytest.raises(ValueError):
        variance_scores([])


class _MeanRegressor:
    """Minimal estimator implementing the fit/predict protocol."""

    def __init__(self):
        self.mean = 0.0

    def fit(self, X, y):
        self.mean = sum(y) / len(y)
        return self

    def predict(self, X):
        return [self.mean for _ in X]


def test_walk_forward_evaluate_reports_per_fold_metrics_only():
    X = [[float(index)] for index in range(40)]
    y = [float(index) * 2 for index in range(40)]

    result = workflows.walk_forward_evaluate(
        _MeanRegressor, X, y, min_train_size=20, test_size=5, step=5
    )

    assert result["method"] == "expanding_walk_forward"
    assert result["fold_count"] == len(result["folds"]) > 0
    assert result["aggregation"] == "per_fold_only_no_implicit_average"
    for fold in result["folds"]:
        assert fold["train_count"] >= 20
        assert fold["test_count"] == 5
        assert "rmse" in fold["metrics"] or fold["metrics"]
        assert all(not isinstance(value, float) or math.isfinite(value) for value in fold["metrics"].values())


def test_walk_forward_evaluate_rejects_mismatched_or_insufficient_data():
    with pytest.raises(ValueError):
        workflows.walk_forward_evaluate(_MeanRegressor, [[1.0], [2.0]], [1.0], min_train_size=1, test_size=1)
    with pytest.raises(ValueError):
        workflows.walk_forward_evaluate(_MeanRegressor, [[float(i)] for i in range(5)], [float(i) for i in range(5)], min_train_size=100, test_size=10)


def test_available_estimators_reports_probe_results_only():
    report = available_estimators()

    assert set(report) == {"scikit_learn", "xgboost", "lightgbm", "catboost"}
    assert all(isinstance(value, bool) for value in report.values())


def test_create_estimator_validates_task_and_kind_before_importing():
    with pytest.raises(ValueError):
        create_estimator("random_forest", task="clustering")
    with pytest.raises(ValueError):
        create_estimator("no_such_estimator")
    if not _installed("sklearn"):
        with pytest.raises(ImportError):
            create_estimator("decision_tree")


def test_create_estimator_returns_an_unfitted_estimator_when_available():
    if not _installed("sklearn"):
        pytest.skip("scikit-learn is not installed in this environment")

    estimator = create_estimator("decision_tree", task="regression", params={"max_depth": 2})

    assert not hasattr(estimator, "classes_")


def test_torch_architectures_fail_closed_without_torch():
    if _installed("torch"):
        model = build_torch_model("mlp", input_size=3)
        assert model is not None
        with pytest.raises(ValueError):
            build_torch_model("unknown_kind", input_size=3)
        return

    with pytest.raises(ImportError):
        build_torch_model("mlp", input_size=3)


def test_reinforcement_helpers_fail_closed_without_gymnasium():
    if _installed("gymnasium"):
        env = make_environment("CartPole-v1")
        assert env is not None
        return

    with pytest.raises(ImportError):
        make_environment("CartPole-v1")
    with pytest.raises(ImportError):
        create_agent("ppo", object())


def test_automl_entry_points_validate_budget_before_importing():
    with pytest.raises(ValueError):
        fit_flaml([[1.0], [2.0]], [1.0, 2.0], time_budget=0)
    with pytest.raises(ValueError):
        fit_autogluon({"a": [1]}, label="a", time_limit=0)
    if not _installed("flaml"):
        with pytest.raises(ImportError):
            fit_flaml([[1.0], [2.0]], [1.0, 2.0])
    if not _installed("autogluon"):
        with pytest.raises(ImportError):
            fit_autogluon({"a": [1]}, label="a")


def test_explainability_never_substitutes_a_fake_explanation():
    if not _installed("shap"):
        with pytest.raises(RuntimeError, match="SHAP is not installed"):
            explain_with_shap(object(), [[1.0]], [[2.0]])
    if not _installed("lime"):
        with pytest.raises(RuntimeError, match="LIME is not installed"):
            explain_with_lime(lambda row: [0.0], [[1.0]], [2.0])
    else:
        with pytest.raises(ValueError):
            explain_with_lime(lambda row: [0.0], [[1.0]], [2.0], mode="no-such-mode")


def test_stage08_error_types_are_value_errors():
    assert issubclass(DatasetAcceptanceError, ValueError)
    assert issubclass(ModelMonitoringError, ValueError)
    with pytest.raises(ValueError):
        raise DatasetAcceptanceError("insufficient dataset evidence")
    with pytest.raises(ValueError):
        raise ModelMonitoringError("monitoring evidence missing")


def test_catalog_components_are_returned_as_copies():
    first = get_component(all_components()[0]["id"])
    first["name"] = "mutated"

    assert get_component(all_components()[0]["id"])["name"] != "mutated"
