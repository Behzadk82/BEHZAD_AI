"""Dependency-light metrics for model evaluation with strict numeric inputs."""
from __future__ import annotations
import math

def _numeric_series(values, name):
    if isinstance(values, (str, bytes)) or not hasattr(values, "__iter__"):
        raise ValueError(f"{name} must be a numeric sequence")
    result = []
    for value in values:
        if isinstance(value, bool):
            raise ValueError(f"{name} must not contain booleans")
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{name} must contain numeric values") from exc
        if not math.isfinite(number):
            raise ValueError(f"{name} must contain finite values")
        result.append(number)
    return result

def regression_metrics(y_true, y_pred):
    actual = _numeric_series(y_true, "y_true")
    predicted = _numeric_series(y_pred, "y_pred")
    if len(actual) != len(predicted) or not actual:
        raise ValueError("y_true/y_pred must be non-empty and equal length")
    errors = [predicted[i] - actual[i] for i in range(len(actual))]
    mae = sum(abs(error) for error in errors) / len(errors)
    rmse = math.sqrt(sum(error * error for error in errors) / len(errors))
    nonzero = [abs(errors[i] / actual[i]) for i in range(len(actual)) if actual[i] != 0]
    mean = sum(actual) / len(actual)
    ss_tot = sum((value - mean) ** 2 for value in actual)
    ss_res = sum(error * error for error in errors)
    return {"mae": mae, "rmse": rmse,
            "mape": sum(nonzero) / len(nonzero) if nonzero else None,
            "r2": 1 - ss_res / ss_tot if ss_tot else None, "n": len(actual)}

def classification_metrics(y_true, y_pred, *, positive_label=1):
    if isinstance(y_true, (str, bytes)) or isinstance(y_pred, (str, bytes)):
        raise ValueError("classification labels must be sequences")
    try:
        actual, predicted = list(y_true), list(y_pred)
    except TypeError as exc:
        raise ValueError("classification labels must be sequences") from exc
    if len(actual) != len(predicted) or not actual:
        raise ValueError("y_true/y_pred must be non-empty and equal length")
    tp = sum(a == positive_label and b == positive_label for a, b in zip(actual, predicted))
    fp = sum(a != positive_label and b == positive_label for a, b in zip(actual, predicted))
    fn = sum(a == positive_label and b != positive_label for a, b in zip(actual, predicted))
    accuracy = sum(a == b for a, b in zip(actual, predicted)) / len(actual)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"accuracy": accuracy, "precision": precision, "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
            "n": len(actual)}
