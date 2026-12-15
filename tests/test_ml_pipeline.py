import pytest

from src.quant_ai_sentiment import ml_pipeline as ml


def test_missing_values_are_preserved_by_default():
    result = ml.prepare_features([[1, None], [2, 4]])
    assert result["values"] == [[1.0, None], [2.0, 4.0]]
    assert result["missing_values_remaining"] == 1
    assert result["missing_mask"][0] == [False, True]


def test_imputation_fit_and_transform_are_explicit():
    train = ml.prepare_features([[1, None], [3, 5]], missing="mean")
    assert train["imputer"]["statistics"] == [2.0, 5.0]
    test = ml.prepare_features([[None, 7]], missing="mean", means=train["imputer"]["statistics"])
    assert test["values"] == [[2.0, 7.0]]


def test_drop_rows_reports_original_indices():
    out = ml.prepare_features([[1, 2], [None, 3], [4, 5]], missing="drop_rows")
    assert out["row_indices"] == [0, 2]


def test_feature_engineering_lag_and_diff():
    out = ml.engineer_features([[2], [5]], ["close"])
    assert out["feature_names"] == ["close", "close__lag1", "close__diff1"]
    assert out["values"] == [[2.0, None, None], [5.0, 2.0, 3.0]]


def test_scaler_reuses_training_statistics():
    scaler = ml.fit_scaler([[1, 10], [3, 20]])
    transformed = ml.transform_features([[5, 30]], scaler)
    assert transformed[0][0] > 0
    assert transformed[0][1] > 0


def test_time_cv_never_shuffles_or_leaks():
    folds = ml.time_series_cv(12, initial_train=6, test_size=2)
    assert len(folds) == 3
    for fold in folds:
        assert max(fold["train_indices"]) < min(fold["test_indices"])


def test_classification_metrics():
    out = ml.evaluate_classification([1, 1, 0, 0], [1, 0, 0, 1])
    assert out["accuracy"] == 0.5
    assert out["precision"] == 0.5
    assert out["recall"] == 0.5
    assert out["f1"] == 0.5


def test_regression_metrics():
    out = ml.evaluate_regression([1, 2, 3], [1, 3, 2])
    assert out["mae"] == pytest.approx(2/3)
    assert out["rmse"] == pytest.approx((2/3)**0.5)


def test_overfitting_assessment():
    out = ml.assess_overfitting({"rmse": 1.0}, {"rmse": 1.4}, tolerance=0.2)
    assert out["overfitting_warning"] is True


def test_monitoring_alert():
    out = ml.monitor_model({"f1": .9, "rmse": 1.0}, {"f1": .7, "rmse": 1.5},
                           metric_directions={"f1": "higher", "rmse": "lower"},
                           thresholds={"f1": .1, "rmse": .2})
    assert out["alert_count"] == 2


def test_reproducibility_record_has_hash():
    record = ml.build_reproducibility_record(dataset_hash="abc", feature_names=["x"],
                                             parameters={"depth": 2}, model_name="baseline")
    assert len(record["record_hash"]) == 64
    assert record["dataset_hash"] == "abc"


def test_invalid_nonfinite_feature_rejected():
    with pytest.raises(ValueError):
        ml.prepare_features([[float("nan")]])


class MeanRegressor:
    def fit(self, X, y):
        self.value = sum(y) / len(y)
        return self
    def predict(self, X):
        return [self.value for _ in X]


def test_time_split_training_produces_oos_metrics():
    out = ml.fit_evaluate_time_split(MeanRegressor, [[i] for i in range(10)],
                                    [float(i) for i in range(10)], test_fraction=0.2)
    assert out["out_of_sample_verified"] is True
    assert out["train_count"] == 8
    assert out["test_count"] == 2


def test_compare_estimators_uses_chronological_holdout():
    out = ml.compare_estimators({"mean": MeanRegressor}, [[i] for i in range(10)],
                                [float(i) for i in range(10)])
    assert out["ranking"][0][0] == "mean"
    assert out["selection_metric"] == "rmse"
