"""Integrated, leakage-aware ML workflow for BEHZAD_AI.

Core path uses the Python standard library and the central SQLite artifact service.
Optional estimators/explainability/tuning integrations are loaded lazily.
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import random
import resource
import statistics
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Sequence

from . import engine
from .service import QuantAISentimentService


def _finite_matrix(rows):
    if not isinstance(rows, (list, tuple)) or not rows:
        raise ValueError("features must be a non-empty matrix")
    width = None
    matrix = []
    for row in rows:
        if not isinstance(row, (list, tuple)) or not row:
            raise ValueError("each feature row must be a non-empty sequence")
        current = []
        if width is None:
            width = len(row)
        if len(row) != width:
            raise ValueError("feature matrix must be rectangular")
        for value in row:
            if value is None:
                current.append(None)
            else:
                number = float(value)
                if not math.isfinite(number):
                    raise ValueError("feature values must be finite or None")
                current.append(number)
        matrix.append(current)
    return matrix, width


def prepare_features(rows, *, missing="preserve", means=None, scales=None):
    """Prepare numeric features; missing values are never silently fabricated.

    preserve: return None values and missing masks.
    drop_rows: drop incomplete rows and return original row indices.
    median/mean: fit imputation statistics on supplied training rows only;
                pass fitted imputer on later datasets to avoid leakage.
    """
    matrix, width = _finite_matrix(rows)
    if missing not in {"preserve", "drop_rows", "mean", "median"}:
        raise ValueError("unsupported missing policy")
    masks = [[v is None for v in row] for row in matrix]
    kept = list(range(len(matrix)))
    if missing == "drop_rows":
        kept = [i for i, row in enumerate(matrix) if all(v is not None for v in row)]
        matrix = [matrix[i] for i in kept]
        masks = [masks[i] for i in kept]
        if not matrix:
            raise ValueError("drop_rows removed every observation")
    imputer = None
    if missing in {"mean", "median"}:
        if means is None:
            stats = []
            for col in range(width):
                present = [row[col] for row in matrix if row[col] is not None]
                if not present:
                    raise ValueError(f"feature {col} has no observed training values")
                stats.append(statistics.fmean(present) if missing == "mean" else statistics.median(present))
            means = stats
        if len(means) != width or any(v is None or not math.isfinite(float(v)) for v in means):
            raise ValueError("invalid imputation statistics")
        means = [float(v) for v in means]
        matrix = [[means[j] if v is None else v for j, v in enumerate(row)] for row in matrix]
        imputer = {"strategy": missing, "statistics": means}
    standardized = None
    if scales is not None:
        if means is None:
            raise ValueError("scaling requires training means")
        standardized = engine.standardize_features(matrix, means=means, scales=scales)
        matrix = standardized["values"]
    return {
        "values": matrix,
        "missing_mask": masks,
        "row_indices": kept,
        "feature_count": width,
        "missing_policy": missing,
        "imputer": imputer,
        "scaler": standardized,
        "missing_values_remaining": sum(sum(row) for row in masks) if missing == "preserve" else 0,
    }


def fit_scaler(train_rows):
    matrix, width = _finite_matrix(train_rows)
    if any(v is None for row in matrix for v in row):
        raise ValueError("fit_scaler requires imputed or complete training features")
    fitted = engine.standardize_features(matrix)
    return {"means": fitted["means"], "scales": fitted["scales"], "feature_count": width}


def transform_features(rows, scaler):
    matrix, width = _finite_matrix(rows)
    if width != scaler["feature_count"]:
        raise ValueError("feature width differs from fitted scaler")
    if any(v is None for row in matrix for v in row):
        raise ValueError("missing values must be handled before scaling")
    return engine.standardize_features(
        matrix, means=scaler["means"], scales=scaler["scales"]
    )["values"]


def engineer_features(rows, feature_names=None, *, include_lags=True, include_differences=True):
    """Deterministic row-wise lag/difference features; no target is inspected."""
    matrix, width = _finite_matrix(rows)
    if any(v is None for row in matrix for v in row):
        raise ValueError("feature engineering requires explicit missing-value handling")
    names = list(feature_names or [f"x{i}" for i in range(width)])
    if len(names) != width or len(set(names)) != width:
        raise ValueError("feature_names must be unique and match feature width")
    out_names = names[:]
    if include_lags:
        out_names += [f"{n}__lag1" for n in names]
    if include_differences:
        out_names += [f"{n}__diff1" for n in names]
    out = []
    for i, row in enumerate(matrix):
        previous = matrix[i-1] if i else [None] * width
        expanded = list(row)
        if include_lags:
            expanded.extend(previous)
        if include_differences:
            expanded.extend([None if p is None else row[j]-p for j, p in enumerate(previous)])
        out.append(expanded)
    return {"values": out, "feature_names": out_names, "warmup_rows": 1 if include_lags or include_differences else 0}


def select_classification_metrics(actual, predicted, *, positive_label=1):
    return engine.classification_metrics(actual, predicted, positive=positive_label)


def evaluate_regression(actual, predicted):
    return engine.regression_evaluation(actual, predicted)


def evaluate_classification(actual, predicted, *, positive_label=1):
    result = engine.classification_metrics(actual, predicted, positive=positive_label)
    result["metric_profile"] = "classification"
    return result


def time_series_cv(length, *, initial_train, test_size, step=None):
    """Expanding-window CV; each test fold is strictly later than its train fold."""
    folds = engine.walk_forward_splits(length, initial_train, test_size, step)
    for fold in folds:
        if max(fold["train_indices"]) >= min(fold["test_indices"]):
            raise AssertionError("temporal leakage in generated fold")
    return folds


def cross_validate(estimator_factory: Callable[[], Any], X, y, *, initial_train, test_size, step=None, task="regression"):
    if len(X) != len(y):
        raise ValueError("X/y length mismatch")
    folds = time_series_cv(len(X), initial_train=initial_train, test_size=test_size, step=step)
    results = []
    for index, fold in enumerate(folds):
        train, test = fold["train_indices"], fold["test_indices"]
        model = estimator_factory()
        model.fit([X[i] for i in train], [y[i] for i in train])
        pred = model.predict([X[i] for i in test])
        metrics = evaluate_regression([y[i] for i in test], pred) if task == "regression" else evaluate_classification([y[i] for i in test], pred)
        results.append({"fold": index, "train_count": len(train), "test_count": len(test), "metrics": metrics})
    return {"method": "expanding_window_time_series", "folds": results, "fold_count": len(results)}


def assess_overfitting(train_metrics, validation_metrics, *, metric="rmse", higher_is_better=False, tolerance=0.15):
    if metric not in train_metrics or metric not in validation_metrics:
        raise ValueError("selected metric missing")
    train, valid = float(train_metrics[metric]), float(validation_metrics[metric])
    if not math.isfinite(train) or not math.isfinite(valid) or tolerance < 0:
        raise ValueError("metrics and tolerance must be finite; tolerance non-negative")
    gap = (train-valid) if higher_is_better else (valid-train)
    relative = gap / max(abs(train), 1e-12)
    return {"metric": metric, "train_value": train, "validation_value": valid,
            "generalization_gap": gap, "relative_gap": relative,
            "overfitting_warning": relative > tolerance,
            "tolerance": tolerance}


def benchmark_callable(fn, *args, **kwargs):
    start = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result = fn(*args, **kwargs)
    elapsed = time.perf_counter() - start
    after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {"result": result, "runtime_seconds": elapsed,
            "peak_rss_before": before, "peak_rss_after": after,
            "peak_rss_unit": "platform_dependent_kilobytes_or_bytes",
            "python": platform.python_version(), "platform": platform.platform()}


def build_reproducibility_record(*, dataset_hash, feature_names, parameters, model_name, code_version=None, seed=7):
    if not dataset_hash or not model_name:
        raise ValueError("dataset_hash and model_name are required")
    canonical = json.dumps({"dataset_hash": dataset_hash, "feature_names": list(feature_names),
        "parameters": parameters, "model_name": model_name, "code_version": code_version, "seed": seed},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {"run_id": str(uuid.uuid4()), "created_at": datetime.now(timezone.utc).isoformat(),
            "dataset_hash": dataset_hash, "feature_names": list(feature_names),
            "parameters": parameters, "model_name": model_name, "code_version": code_version,
            "random_seed": seed, "environment": {"python": platform.python_version(), "platform": platform.platform()},
            "record_hash": hashlib.sha256(canonical.encode()).hexdigest()}


class MLModelRegistry:
    """Stores model metadata and evaluation artifacts in the existing central DB."""
    def __init__(self, service=None):
        self.service = service or QuantAISentimentService()

    def register(self, model_key, record, metrics, *, task, status="evaluated"):
        if task not in {"classification", "regression", "forecasting", "other"}:
            raise ValueError("invalid task")
        payload = {"model_key": model_key, "record": record, "metrics": metrics,
                   "task": task, "status": status}
        saved = self.service.save("ai", model_key, "ml_model_run", payload)
        return saved

    def history(self, model_key, limit=50):
        return self.service.history("ai", model_key, limit=limit)

    def record_monitoring(self, model_key, reference_metrics, current_metrics, *,
                          metric_directions, thresholds, observed_at=None):
        assessment = monitor_model(reference_metrics, current_metrics,
                                   metric_directions=metric_directions,
                                   thresholds=thresholds)
        payload = {"reference_metrics": reference_metrics,
                   "current_metrics": current_metrics, "assessment": assessment,
                   "observed_at": observed_at or datetime.now(timezone.utc).isoformat()}
        return self.service.save("ai", model_key, "ml_monitoring", payload)


def monitor_model(reference_metrics, current_metrics, *, metric_directions, thresholds):
    """Compare same metrics across time; caller must ensure comparable populations."""
    checks = {}
    for name, direction in metric_directions.items():
        if name not in reference_metrics or name not in current_metrics:
            checks[name] = {"status": "insufficient_data"}
            continue
        old, new = float(reference_metrics[name]), float(current_metrics[name])
        if not math.isfinite(old) or not math.isfinite(new):
            raise ValueError("monitoring metrics must be finite")
        delta = new-old
        deterioration = (-delta if direction == "higher" else delta)
        limit = float(thresholds.get(name, 0))
        checks[name] = {"reference": old, "current": new, "delta": delta,
                        "deterioration": deterioration,
                        "status": "alert" if deterioration > limit else "ok"}
    return {"checks": checks, "alert_count": sum(v.get("status") == "alert" for v in checks.values()),
            "population_comparability_required": True}


def optimize_with_optuna(objective, *, n_trials=50, direction="minimize", seed=7):
    try:
        import optuna
    except ImportError as exc:
        raise RuntimeError("Optuna is optional; install requirements-ml.txt") from exc
    sampler = optuna.samplers.TPESampler(seed=seed)
    study = optuna.create_study(direction=direction, sampler=sampler)
    study.optimize(objective, n_trials=n_trials)
    return {"best_value": study.best_value, "best_params": study.best_params,
            "trials": len(study.trials), "direction": direction}


def explain_with_shap(model, background, samples):
    try:
        import shap
    except ImportError as exc:
        raise RuntimeError("SHAP is optional; install requirements-ml.txt") from exc
    explainer = shap.Explainer(model, background)
    values = explainer(samples)
    return {"values": values.values.tolist(), "base_values": values.base_values.tolist(),
            "feature_names": list(values.feature_names or [])}


def create_fastapi_app():
    try:
        from fastapi import FastAPI, HTTPException
        from pydantic import BaseModel
    except ImportError as exc:
        raise RuntimeError("FastAPI is optional; install requirements-api.txt") from exc

    app = FastAPI(title="BEHZAD_AI ML API", version="1.0.0")

    class ClassificationRequest(BaseModel):
        actual: list
        predicted: list
        positive_label: Any = 1

    class RegressionRequest(BaseModel):
        actual: list[float]
        predicted: list[float]

    @app.get("/health")
    def health():
        return {"ok": True, "service": "behzad_ai_ml_api"}

    @app.post("/metrics/classification")
    def classification(req: ClassificationRequest):
        try:
            return evaluate_classification(req.actual, req.predicted, positive_label=req.positive_label)
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    @app.post("/metrics/regression")
    def regression(req: RegressionRequest):
        try:
            return evaluate_regression(req.actual, req.predicted)
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    return app


def fit_evaluate_time_split(estimator_factory, X, y, *, test_fraction=0.2, task="regression"):
    """Train on earlier observations and evaluate once on the later holdout."""
    if len(X) != len(y):
        raise ValueError("X/y length mismatch")
    train_x, test_x = engine.time_split(list(zip(X, y)), test_fraction=test_fraction)
    train_X = [item[0] for item in train_x]
    train_y = [item[1] for item in train_x]
    test_X = [item[0] for item in test_x]
    test_y = [item[1] for item in test_x]
    model = estimator_factory()
    started = time.perf_counter()
    model.fit(train_X, train_y)
    train_predictions = model.predict(train_X)
    train_seconds = time.perf_counter() - started
    test_started = time.perf_counter()
    predictions = model.predict(test_X)
    inference_seconds = time.perf_counter() - test_started
    if task == "regression":
        train_metrics = evaluate_regression(train_y, train_predictions)
        test_metrics = evaluate_regression(test_y, predictions)
    elif task == "classification":
        train_metrics = evaluate_classification(train_y, train_predictions)
        test_metrics = evaluate_classification(test_y, predictions)
    else:
        raise ValueError("task must be regression or classification")
    primary = "rmse" if task == "regression" else "f1"
    overfit = assess_overfitting(
        train_metrics, test_metrics, metric=primary,
        higher_is_better=(task == "classification")
    )
    return {
        "model": model, "task": task,
        "train_count": len(train_X), "test_count": len(test_X),
        "train_metrics": train_metrics, "out_of_sample_metrics": test_metrics,
        "overfitting": overfit,
        "fit_and_train_prediction_seconds": train_seconds,
        "inference_seconds": inference_seconds,
        "out_of_sample_verified": True,
    }


def compare_estimators(estimators, X, y, *, test_fraction=0.2, task="regression"):
    """Compare named estimator factories on the exact same chronological holdout."""
    if not isinstance(estimators, dict) or not estimators:
        raise ValueError("estimators must be a non-empty name-to-factory mapping")
    results = {}
    for name, factory in estimators.items():
        result = fit_evaluate_time_split(
            factory, X, y, test_fraction=test_fraction, task=task
        )
        result.pop("model", None)
        results[str(name)] = result
    metric = "rmse" if task == "regression" else "f1"
    reverse = task == "classification"
    ranking = sorted(
        ((name, item["out_of_sample_metrics"][metric]) for name, item in results.items()),
        key=lambda pair: pair[1], reverse=reverse
    )
    return {"task": task, "selection_metric": metric, "ranking": ranking, "models": results}
