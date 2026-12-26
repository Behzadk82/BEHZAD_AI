"""Model lifecycle helpers. No database, file, network, or project-core coupling."""
from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping

from .evaluation.splits import chronological_holdout, walk_forward_splits, purged_time_splits
from .evaluation.metrics import regression_metrics, classification_metrics


def _validate_finite_json(value, path="root"):
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{path} contains a non-finite number")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate_finite_json(item, f"{path}[{index}]")
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"{path} object keys must be strings")
            _validate_finite_json(item, f"{path}.{key}")
        return
    raise ValueError(f"{path} contains unsupported type {type(value).__name__}")


def fit_optional_estimator(estimator, X_train, y_train, X_test, *, task="regression"):
    if task not in {"regression", "classification"}:
        raise ValueError("invalid task")
    if not hasattr(estimator, "fit") or not hasattr(estimator, "predict"):
        raise TypeError("estimator must implement fit and predict")
    if len(X_train) != len(y_train) or not X_train or not X_test:
        raise ValueError("invalid training/test arrays")
    estimator.fit(X_train, y_train)
    predictions = estimator.predict(X_test)
    result = {
        "predictions": list(predictions),
        "estimator_class": estimator.__class__.__name__,
        "train_count": len(X_train),
        "test_count": len(X_test),
        "task": task,
        "fit_status": "completed",
        "feature_preprocessing": "caller_managed_explicitly",
    }
    if task == "classification" and hasattr(estimator, "predict_proba"):
        probabilities = estimator.predict_proba(X_test)
        result["probabilities"] = probabilities.tolist() if hasattr(probabilities, "tolist") else list(probabilities)
    return result


def dataset_fingerprint(X, y):
    """Hash a deterministic JSON representation of a finite numeric feature matrix and labels."""
    if isinstance(X, (str, bytes)):
        raise ValueError("X must be a non-empty numeric matrix")
    try:
        iterator = iter(X)
    except TypeError as exc:
        raise ValueError("X must be a non-empty numeric matrix") from exc
    rows = []
    for row in iterator:
        if isinstance(row, (str, bytes)):
            raise ValueError("X rows must be numeric sequences, not strings")
        try:
            rows.append(list(row))
        except TypeError as exc:
            raise ValueError("X rows must be numeric sequences") from exc
    if not rows or not rows[0]:
        raise ValueError("X must be a non-empty numeric matrix")
    width = len(rows[0])
    normalized_X = []
    for row in rows:
        if len(row) != width:
            raise ValueError("X must be rectangular")
        normalized_row = []
        for value in row:
            if isinstance(value, bool):
                raise ValueError("X must not contain boolean features")
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError("X must contain numeric features") from exc
            if not math.isfinite(number):
                raise ValueError("X must contain non-finite features")
            normalized_row.append(number)
        normalized_X.append(normalized_row)
    if isinstance(y, (str, bytes)):
        raise ValueError("y must be a label sequence, not a string")
    try:
        labels = list(y)
    except TypeError as exc:
        raise ValueError("y must be a label sequence") from exc
    if len(labels) != len(normalized_X):
        raise ValueError("X and y must have the same number of rows")
    payload = {"X": normalized_X, "y": labels}
    _validate_finite_json(payload)
    try:
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("dataset must be finite and JSON-serializable") from exc
    return hashlib.sha256(encoded).hexdigest()


def model_card(*, model_name, model_version, task, feature_names, parameters, dataset_hash,
               code_version=None, random_seed=None, environment=None, limitations=None):
    if any(not isinstance(value, str) or not value.strip()
           for value in (model_name, model_version, task, dataset_hash)):
        raise ValueError("model identity, task and dataset hash are required")
    if len(dataset_hash.strip()) != 64 or any(
        character not in "0123456789abcdefABCDEF" for character in dataset_hash.strip()
    ):
        raise ValueError("dataset_hash must be a SHA-256 hexadecimal digest")
    if task not in {"regression", "classification"}:
        raise ValueError("task must be regression or classification")
    if not isinstance(feature_names, (list, tuple)) or not feature_names:
        raise ValueError("feature_names must be a non-empty sequence")
    names = list(feature_names)
    if any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("feature names must be non-empty strings")
    if len(set(names)) != len(names):
        raise ValueError("feature names must be unique")
    if not isinstance(parameters, Mapping):
        raise ValueError("parameters must be a mapping")
    if environment is not None and not isinstance(environment, Mapping):
        raise ValueError("environment must be a mapping")
    if limitations is not None and (
        not isinstance(limitations, (list, tuple))
        or any(not isinstance(item, str) or not item.strip() for item in limitations)
    ):
        raise ValueError("limitations must be a sequence of non-empty strings")
    if random_seed is not None and (
        isinstance(random_seed, bool) or not isinstance(random_seed, int) or random_seed < 0
    ):
        raise ValueError("random_seed must be a non-negative integer")
    if code_version is not None and (
        not isinstance(code_version, str) or not code_version.strip()
    ):
        raise ValueError("code_version must be a non-empty string when supplied")
    metadata = {
        "parameters": dict(parameters),
        "environment": dict(environment or {}),
        "limitations": list(limitations or []),
    }
    _validate_finite_json(metadata, "model_card")
    return {
        "model_name": model_name.strip(),
        "model_version": model_version.strip(),
        "task": task,
        "feature_names": names,
        **metadata,
        "dataset_hash": dataset_hash.strip().lower(),
        "code_version": code_version,
        "random_seed": random_seed,
        "preprocessing_policy": "fit transformations on training partition only; no implicit imputation",
        "evaluation_policy": "chronological or purged time split for market time series",
    }


__all__ = [
    "chronological_holdout", "walk_forward_splits", "purged_time_splits",
    "fit_optional_estimator", "regression_metrics", "classification_metrics",
    "dataset_fingerprint", "model_card",
]
