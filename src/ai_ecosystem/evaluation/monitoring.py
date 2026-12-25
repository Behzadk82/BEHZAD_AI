"""In-memory model monitoring and alert decision rules; delivery is adapter-owned."""
from __future__ import annotations
import math
from .drift import assess_drift

def _bounded_number(value, name, *, minimum=0.0, maximum=None):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(number) or number < minimum or (maximum is not None and number > maximum):
        raise ValueError(f"{name} is outside the accepted finite range")
    return number

def evaluate_model_health(*, reference_features: dict, current_features: dict,
                          max_error_rate=None, observed_error_rate=None,
                          max_latency_ms=None, observed_latency_ms=None):
    if not isinstance(reference_features, dict) or not isinstance(current_features, dict):
        raise ValueError("reference_features and current_features must be mappings")
    if set(reference_features) != set(current_features):
        raise ValueError("reference/current feature keys must match")
    feature_results = {k:assess_drift(reference_features[k],current_features[k])
                       for k in sorted(reference_features)}
    alerts, not_evaluated = [], []
    for name, result in feature_results.items():
        if result["level"] != "normal":
            alerts.append({"type":"feature_drift","feature":name,"severity":result["level"]})
    if max_error_rate is not None:
        limit = _bounded_number(max_error_rate,"max_error_rate",maximum=1.0)
        if observed_error_rate is None:
            not_evaluated.append("observed_error_rate")
        else:
            observed = _bounded_number(observed_error_rate,"observed_error_rate",maximum=1.0)
            if observed > limit:
                alerts.append({"type":"error_rate","severity":"critical","observed":observed,"limit":limit})
    elif observed_error_rate is not None:
        _bounded_number(observed_error_rate,"observed_error_rate",maximum=1.0)
        not_evaluated.append("max_error_rate")
    if max_latency_ms is not None:
        limit = _bounded_number(max_latency_ms,"max_latency_ms")
        if limit <= 0:
            raise ValueError("max_latency_ms must be positive")
        if observed_latency_ms is None:
            not_evaluated.append("observed_latency_ms")
        else:
            observed = _bounded_number(observed_latency_ms,"observed_latency_ms")
            if observed > limit:
                alerts.append({"type":"latency","severity":"warning","observed":observed,"limit":limit})
    elif observed_latency_ms is not None:
        _bounded_number(observed_latency_ms,"observed_latency_ms")
        not_evaluated.append("max_latency_ms")
    status = "alert" if alerts else "awaiting_metrics" if not_evaluated else "healthy"
    return {"status":status,"feature_drift":feature_results,"alerts":alerts,
            "not_evaluated":not_evaluated,"delivery":"not_configured_in_implementation_phase"}
