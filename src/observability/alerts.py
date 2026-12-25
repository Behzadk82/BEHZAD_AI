"""Declarative threshold alert evaluation; no notification delivery."""
from __future__ import annotations

import math


_OPERATORS = {
    "gt": lambda value, threshold: value > threshold,
    "gte": lambda value, threshold: value >= threshold,
    "lt": lambda value, threshold: value < threshold,
    "lte": lambda value, threshold: value <= threshold,
    "eq": lambda value, threshold: value == threshold,
}


def evaluate_alert_rules(metric_values, rules):
    if not isinstance(metric_values, dict) or not isinstance(rules, list):
        raise ValueError("metric_values mapping and rules list are required")
    alerts = []
    seen = set()
    for index, rule in enumerate(rules):
        if not isinstance(rule, dict):
            raise ValueError(f"rules[{index}] must be a mapping")
        alert_id = rule.get("alert_id")
        metric_name = rule.get("metric_name")
        operator = rule.get("operator")
        severity = rule.get("severity", "WARNING")
        if not isinstance(alert_id, str) or not alert_id.strip() or alert_id in seen:
            raise ValueError("alert IDs must be unique non-empty strings")
        seen.add(alert_id)
        if not isinstance(metric_name, str) or not metric_name.strip():
            raise ValueError("metric_name is required")
        if operator not in _OPERATORS:
            raise ValueError("alert operator is invalid")
        if severity not in {"INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("alert severity is invalid")
        threshold = rule.get("threshold")
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(float(threshold)):
            raise ValueError("alert threshold must be finite numeric")
        observed = metric_values.get(metric_name)
        if observed is None:
            alerts.append({
                "alert_id": alert_id, "status": "NO_DATA",
                "metric_name": metric_name, "severity": severity,
            })
            continue
        if isinstance(observed, bool) or not isinstance(observed, (int, float)) or not math.isfinite(float(observed)):
            raise ValueError(f"metric value for {metric_name} must be finite numeric")
        triggered = _OPERATORS[operator](float(observed), float(threshold))
        alerts.append({
            "alert_id": alert_id,
            "status": "FIRING" if triggered else "OK",
            "metric_name": metric_name,
            "observed_value": float(observed),
            "operator": operator,
            "threshold": float(threshold),
            "severity": severity,
            "notification_sent": False,
        })
    return {
        "alerts": alerts,
        "firing_count": sum(item["status"] == "FIRING" for item in alerts),
        "no_data_count": sum(item["status"] == "NO_DATA" for item in alerts),
        "notification_delivery": "disabled",
        "persistence": "disabled",
    }


__all__ = ["evaluate_alert_rules"]
