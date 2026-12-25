"""Probability calibration diagnostics for research classification models."""
from __future__ import annotations

import math


def _finite(values, name):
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


def probability_calibration(y_true, probabilities, *, positive_label=1, bins=10):
    """Return Brier score, reliability bins and expected calibration error.

    Probabilities must be predictions for the explicitly selected positive
    class, not class labels or unverified model scores.
    """
    actual = list(y_true) if not isinstance(y_true, (str, bytes)) else []
    probs = _finite(probabilities, "probabilities")
    if not actual or len(actual) != len(probs):
        raise ValueError("y_true and probabilities must be non-empty and equal length")
    if isinstance(bins, bool) or not isinstance(bins, int) or not 2 <= bins <= 100:
        raise ValueError("bins must be an integer in 2..100")
    if any(value not in (0, 1, False, True) for value in actual):
        raise ValueError("y_true must contain binary labels only")
    if any(value < 0 or value > 1 for value in probs):
        raise ValueError("probabilities must be in [0, 1]")

    labels = [1 if value == positive_label else 0 for value in actual]
    brier = sum((p - y) ** 2 for p, y in zip(probs, labels)) / len(labels)
    buckets = [{"count": 0, "probability_sum": 0.0, "positive_sum": 0} for _ in range(bins)]
    for label, probability in zip(labels, probs):
        index = min(bins - 1, int(probability * bins))
        bucket = buckets[index]
        bucket["count"] += 1
        bucket["probability_sum"] += probability
        bucket["positive_sum"] += label

    reliability = []
    ece = 0.0
    for index, bucket in enumerate(buckets):
        count = bucket["count"]
        if not count:
            continue
        mean_probability = bucket["probability_sum"] / count
        observed_rate = bucket["positive_sum"] / count
        gap = abs(mean_probability - observed_rate)
        ece += count / len(labels) * gap
        reliability.append({
            "bin_lower": index / bins,
            "bin_upper": (index + 1) / bins,
            "count": count,
            "mean_predicted_probability": mean_probability,
            "observed_positive_rate": observed_rate,
            "absolute_calibration_error": gap,
        })
    return {
        "status": "evaluated",
        "sample_count": len(labels),
        "positive_label": positive_label,
        "brier_score": brier,
        "expected_calibration_error": ece,
        "reliability_bins": reliability,
        "method": "equal_width_probability_bins",
        "scope": "research_diagnostic_not_a_guarantee_of_future_calibration",
    }


def threshold_diagnostics(y_true, probabilities, *, positive_label=1, thresholds=None):
    """Evaluate explicit probability cutoffs without selecting one automatically."""
    actual = list(y_true) if not isinstance(y_true, (str, bytes)) else []
    probs = _finite(probabilities, "probabilities")
    if not actual or len(actual) != len(probs):
        raise ValueError("y_true and probabilities must be non-empty and equal length")
    if any(value not in (0, 1, False, True) for value in actual):
        raise ValueError("y_true must contain binary labels only")
    if any(value < 0 or value > 1 for value in probs):
        raise ValueError("probabilities must be in [0, 1]")
    selected = [0.5] if thresholds is None else _finite(thresholds, "thresholds")
    if not selected or any(value < 0 or value > 1 for value in selected):
        raise ValueError("thresholds must be non-empty values in [0, 1]")
    labels = [1 if value == positive_label else 0 for value in actual]
    results = []
    for threshold in selected:
        predicted = [1 if value >= threshold else 0 for value in probs]
        tp = sum(a == 1 and p == 1 for a, p in zip(labels, predicted))
        fp = sum(a == 0 and p == 1 for a, p in zip(labels, predicted))
        fn = sum(a == 1 and p == 0 for a, p in zip(labels, predicted))
        tn = len(labels) - tp - fp - fn
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        results.append({
            "threshold": threshold, "true_positive": tp, "false_positive": fp,
            "false_negative": fn, "true_negative": tn,
            "precision": precision, "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
            "accuracy": (tp + tn) / len(labels),
        })
    return {
        "status": "evaluated", "sample_count": len(labels),
        "thresholds": results, "threshold_selection": "operator_supplied_no_automatic_optimization",
    }


def evaluate_estimator_probabilities(
    estimator, X, y_true, *, positive_label=1, bins=10, thresholds=None
):
    """Evaluate an already-fitted classifier using its explicit predict_proba output."""
    if not hasattr(estimator, "predict_proba"):
        raise ValueError("estimator must expose predict_proba; decision scores are not probabilities")
    classes = getattr(estimator, "classes_", None)
    if classes is None:
        raise ValueError("estimator classes_ is required to identify the positive class")
    class_values = list(classes)
    if positive_label not in class_values:
        raise ValueError("positive_label is absent from estimator classes_")
    try:
        matrix = estimator.predict_proba(X)
    except Exception as exc:
        raise ValueError(f"predict_proba failed: {type(exc).__name__}") from exc
    rows = list(matrix)
    if not rows:
        raise ValueError("predict_proba returned no rows")
    column = class_values.index(positive_label)
    probabilities = []
    for row in rows:
        values = _finite(row, "predict_proba row")
        if len(values) != len(class_values):
            raise ValueError("predict_proba output width does not match estimator classes_")
        if any(value < 0 or value > 1 for value in values):
            raise ValueError("predict_proba values must be in [0, 1]")
        if abs(sum(values) - 1.0) > 1e-6:
            raise ValueError("predict_proba rows must sum to 1")
        probabilities.append(values[column])
    calibration = probability_calibration(
        y_true, probabilities, positive_label=positive_label, bins=bins
    )
    thresholds_result = threshold_diagnostics(
        y_true, probabilities, positive_label=positive_label, thresholds=thresholds
    )
    return {
        "calibration": calibration,
        "threshold_diagnostics": thresholds_result,
        "probability_source": "estimator.predict_proba",
        "automatic_threshold_selection": False,
    }


__all__ = [
    "probability_calibration", "threshold_diagnostics",
    "evaluate_estimator_probabilities",
]
