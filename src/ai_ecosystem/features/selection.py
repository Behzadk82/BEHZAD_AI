"""Feature screening helpers. Input matrices are row-major and never imputed."""
from __future__ import annotations

import math


def _numeric_matrix(X):
    if isinstance(X, (str, bytes)):
        raise ValueError("X must be a non-empty rectangular numeric matrix")
    try:
        iterator = iter(X)
    except TypeError as exc:
        raise ValueError("X must be a non-empty rectangular numeric matrix") from exc
    rows = []
    for row in iterator:
        if isinstance(row, (str, bytes)):
            raise ValueError("X rows must be numeric sequences, not strings")
        try:
            rows.append(list(row))
        except TypeError as exc:
            raise ValueError("X rows must be numeric sequences") from exc
    if not rows or not rows[0]:
        raise ValueError("X must be a non-empty rectangular matrix")
    width = len(rows[0])
    normalized = []
    for row in rows:
        if isinstance(row, (str, bytes)):
            raise ValueError("X rows must be numeric sequences, not strings")
        if len(row) != width:
            raise ValueError("X must be rectangular")
        values = []
        for value in row:
            if isinstance(value, bool):
                raise ValueError("X must not contain boolean values")
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError("X must contain numeric values") from exc
            if not math.isfinite(number):
                raise ValueError("X contains non-finite values")
            values.append(number)
        normalized.append(values)
    return normalized


def _columns(X):
    rows = _numeric_matrix(X)
    return [list(column) for column in zip(*rows)]


def _finite_threshold(value, name, *, minimum=0.0, maximum=None, inclusive_min=True):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    if (number < minimum if inclusive_min else number <= minimum) or (
        maximum is not None and number > maximum
    ):
        raise ValueError(f"{name} is outside the accepted range")
    return number


def variance_scores(X):
    cols = _columns(X)
    scores = []
    for column in cols:
        mean = sum(column) / len(column)
        scores.append(sum((value - mean) ** 2 for value in column) / len(column))
    return scores


def variance_filter(X, *, threshold=0.0):
    threshold = _finite_threshold(threshold, "threshold")
    rows = _numeric_matrix(X)
    scores = variance_scores(rows)
    kept = [index for index, value in enumerate(scores) if value > threshold]
    return {
        "selected_indices": kept,
        "scores": scores,
        "X_selected": [[row[index] for index in kept] for row in rows],
        "threshold": threshold,
    }


def correlation_prune(X, *, threshold=0.98):
    threshold = _finite_threshold(
        threshold, "threshold", minimum=0.0, maximum=1.0, inclusive_min=False
    )
    rows = _numeric_matrix(X)
    cols = [list(column) for column in zip(*rows)]
    kept, dropped = [], []
    for index, column in enumerate(cols):
        redundant = False
        for previous in kept:
            other = cols[previous]
            mean_a, mean_b = sum(column) / len(column), sum(other) / len(other)
            var_a = sum((value - mean_a) ** 2 for value in column)
            var_b = sum((value - mean_b) ** 2 for value in other)
            if var_a == 0 or var_b == 0:
                correlation = 1.0 if var_a == var_b == 0 else 0.0
            else:
                covariance = sum(
                    (a - mean_a) * (b - mean_b)
                    for a, b in zip(column, other)
                )
                correlation = covariance / math.sqrt(var_a * var_b)
            if abs(correlation) >= threshold:
                redundant = True
                break
        (dropped if redundant else kept).append(index)
    return {
        "selected_indices": kept,
        "dropped_indices": dropped,
        "X_selected": [[row[index] for index in kept] for row in rows],
        "threshold": threshold,
    }


def model_feature_importance(estimator, feature_names=None):
    values = getattr(estimator, "feature_importances_", None)
    if values is None:
        coefficients = getattr(estimator, "coef_", None)
        if coefficients is None:
            raise TypeError("estimator exposes neither feature_importances_ nor coef_")
        if hasattr(coefficients, "tolist"):
            coefficients = coefficients.tolist()
        if not isinstance(coefficients, (list, tuple)) or not coefficients:
            raise ValueError("estimator coefficients must be a non-empty sequence")
        if isinstance(coefficients[0], (list, tuple)):
            width = len(coefficients[0])
            if width < 1 or any(len(row) != width for row in coefficients):
                raise ValueError("inconsistent coefficient matrix")
            matrix = []
            for row in coefficients:
                normalized = []
                for value in row:
                    if isinstance(value, bool):
                        raise ValueError("boolean coefficients are not valid")
                    try:
                        number = float(value)
                    except (TypeError, ValueError, OverflowError) as exc:
                        raise ValueError("coefficients must be numeric") from exc
                    if not math.isfinite(number):
                        raise ValueError("coefficients must be finite")
                    normalized.append(number)
                matrix.append(normalized)
            values = [sum(abs(row[index]) for row in matrix) / len(matrix)
                      for index in range(width)]
        else:
            values = []
            for value in coefficients:
                if isinstance(value, bool):
                    raise ValueError("boolean coefficients are not valid")
                try:
                    number = float(value)
                except (TypeError, ValueError, OverflowError) as exc:
                    raise ValueError("coefficients must be numeric") from exc
                if not math.isfinite(number):
                    raise ValueError("coefficients must be finite")
                values.append(abs(number))
    if hasattr(values, "tolist"):
        values = values.tolist()
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError("feature importance values must be a non-empty sequence")
    normalized_values = []
    for value in values:
        if isinstance(value, bool):
            raise ValueError("boolean feature importance is not valid")
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("feature importance must be numeric") from exc
        if not math.isfinite(number) or number < 0:
            raise ValueError("feature importance must be finite and non-negative")
        normalized_values.append(number)
    if feature_names is not None and not isinstance(feature_names, (list, tuple)):
        raise ValueError("feature_names must be a list or tuple")
    names = list(feature_names) if feature_names is not None else [
        f"feature_{index}" for index in range(len(normalized_values))
    ]
    if len(names) != len(normalized_values):
        raise ValueError("feature_names length mismatch")
    if any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("feature names must be non-empty strings")
    if len(set(names)) != len(names):
        raise ValueError("feature names must be unique")
    return sorted(
        ({"feature": name, "importance": value}
         for name, value in zip(names, normalized_values)),
        key=lambda item: item["importance"],
        reverse=True,
    )
