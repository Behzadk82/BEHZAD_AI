"""Persisted, source-aware feature and prediction drift monitoring."""
from __future__ import annotations

from datetime import datetime, timezone

from .evaluation.drift import assess_drift


class ModelMonitoringError(ValueError):
    pass


def assess_feature_drift(reference_features, current_features, *, thresholds=None):
    if not isinstance(reference_features, dict) or not isinstance(current_features, dict):
        raise ModelMonitoringError("reference_features and current_features must be mappings")
    if not reference_features or set(reference_features) != set(current_features):
        raise ModelMonitoringError("reference/current feature names must be non-empty and identical")
    limits = dict(thresholds or {})
    unknown = set(limits) - {"psi_warning", "psi_critical", "mean_shift_warning"}
    if unknown:
        raise ModelMonitoringError("unsupported drift thresholds: " + ", ".join(sorted(unknown)))
    checks = {}
    for name in sorted(reference_features):
        if not isinstance(name, str) or not name.strip():
            raise ModelMonitoringError("feature names must be non-empty strings")
        checks[name] = assess_drift(
            reference_features[name], current_features[name], **limits
        )
    levels = [item["level"] for item in checks.values()]
    overall = "critical" if "critical" in levels else (
        "warning" if "warning" in levels else "normal"
    )
    return {
        "status": overall,
        "feature_count": len(checks),
        "checks": checks,
        "thresholds": limits,
        "method": "per_feature_psi_and_standardized_mean_shift",
        "limitations": [
            "Univariate diagnostics do not detect all multivariate drift.",
            "Reference and current windows must be selected without temporal leakage.",
            "Drift is a monitoring signal, not proof of model failure or market regime change.",
        ],
    }


class PersistentModelMonitoring:
    def __init__(self, integration):
        if not hasattr(integration, "service"):
            raise TypeError("integration must provide the central artifact service")
        self.integration = integration
        self.service = integration.service

    def assess_and_record(
        self, model_name, reference_features, current_features, *,
        observed_at=None, thresholds=None, source_ids=None, run_id=None,
    ):
        result = assess_feature_drift(
            reference_features, current_features, thresholds=thresholds
        )
        timestamp = observed_at or datetime.now(timezone.utc).isoformat()
        try:
            parsed = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
        except ValueError as exc:
            raise ModelMonitoringError("observed_at must be an ISO timestamp with timezone") from exc
        if parsed.tzinfo is None:
            raise ModelMonitoringError("observed_at must include a timezone")
        payload = {
            "model_name": model_name,
            "run_id": run_id,
            "observed_at": parsed.astimezone(timezone.utc).isoformat(),
            "source_ids": sorted(set(source_ids or [])),
            "assessment": result,
            "reference_sample_counts": {
                key: len(value) for key, value in reference_features.items()
            },
            "current_sample_counts": {
                key: len(value) for key, value in current_features.items()
            },
        }
        saved = self.service.save("ai", model_name, "ml_feature_monitoring", payload)
        return {"registry": saved, "monitoring": payload}


__all__ = ["ModelMonitoringError", "PersistentModelMonitoring", "assess_feature_drift"]
