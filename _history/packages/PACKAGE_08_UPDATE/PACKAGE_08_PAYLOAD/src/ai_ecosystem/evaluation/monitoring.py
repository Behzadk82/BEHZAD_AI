"""In-memory model monitoring and alert decision rules; delivery is adapter-owned."""
from __future__ import annotations
from .drift import assess_drift


def evaluate_model_health(*, reference_features: dict, current_features: dict,
                          max_error_rate=None, observed_error_rate=None,
                          max_latency_ms=None, observed_latency_ms=None):
    if set(reference_features)!=set(current_features):
        raise ValueError("reference/current feature keys must match")
    feature_results={k:assess_drift(reference_features[k],current_features[k]) for k in sorted(reference_features)}
    alerts=[]
    for name,result in feature_results.items():
        if result["level"]!="normal": alerts.append({"type":"feature_drift","feature":name,"severity":result["level"]})
    if max_error_rate is not None and observed_error_rate is not None and observed_error_rate>max_error_rate:
        alerts.append({"type":"error_rate","severity":"critical","observed":observed_error_rate,"limit":max_error_rate})
    if max_latency_ms is not None and observed_latency_ms is not None and observed_latency_ms>max_latency_ms:
        alerts.append({"type":"latency","severity":"warning","observed":observed_latency_ms,"limit":max_latency_ms})
    return {"status":"alert" if alerts else "healthy","feature_drift":feature_results,"alerts":alerts,
            "delivery":"not_configured_in_implementation_phase"}
