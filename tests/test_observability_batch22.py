import pytest

from src.observability.alerts import evaluate_alert_rules
from src.observability.events import build_operational_event, redact_sensitive
from src.observability.health import evaluate_component_readiness
from src.observability.metrics import InMemoryMetricsRegistry


def test_structured_events_redact_secret_fields_and_string_tokens():
    source = {
        "api_key": "do-not-leak",
        "nested": {"password": "also-secret", "status": "ok"},
        "message": "request failed with Bearer abc.def.token",
        "detail": "api_key=xyz123 denied",
    }
    cleaned = redact_sensitive(source)
    assert cleaned["api_key"] == "[REDACTED]"
    assert cleaned["nested"]["password"] == "[REDACTED]"
    assert "abc.def.token" not in cleaned["message"]
    assert "xyz123" not in cleaned["detail"]

    event = build_operational_event(
        event_name="provider.request",
        component="market_data",
        severity="WARNING",
        status="timeout",
        timestamp="2026-12-25T10:00:00Z",
        trace_id="trace-1",
        duration_ms=120.5,
        details=source,
        tags={"provider": "fixture"},
    )
    assert event["details"]["api_key"] == "[REDACTED]"
    assert len(event["event_hash"]) == 64
    with pytest.raises(ValueError, match="timezone"):
        build_operational_event(
            event_name="test", component="test",
            timestamp="2026-12-25T10:00:00",
        )


def test_metrics_registry_tracks_counters_gauges_histograms_and_bounds_labels():
    metrics = InMemoryMetricsRegistry(max_series=3)
    assert metrics.increment("requests_total", labels={"component": "api"}) == 1
    assert metrics.increment("requests_total", 2, labels={"component": "api"}) == 3
    assert metrics.set_gauge("queue_depth", 4) == 4
    observed = metrics.observe("request_duration_ms", 10)
    observed = metrics.observe("request_duration_ms", 20)
    assert observed["count"] == 2
    assert observed["sum"] == 30
    assert observed["max"] == 20
    assert metrics.snapshot()["series_count"] == 3
    with pytest.raises(ValueError, match="series limit"):
        metrics.increment("new_metric")
    with pytest.raises(ValueError, match="sensitive"):
        metrics.increment("requests_total", labels={"user_id": "123"})
    with pytest.raises(ValueError, match="sensitive"):
        metrics.increment("requests_total", labels={"environment": "person@example.com"})
    with pytest.raises(ValueError, match="finite"):
        metrics.set_gauge("bad", float("nan"))


def test_readiness_aggregation_fails_closed_for_missing_or_unavailable_required_components():
    ready = evaluate_component_readiness(
        {
            "api": {"status": "HEALTHY", "critical": True},
            "database": {"status": "HEALTHY", "critical": True},
            "dashboard": {"status": "DEGRADED", "critical": False},
        },
        required_components=["api", "database"],
        observed_at="2026-12-25T10:00:00Z",
    )
    assert ready["status"] == "READY"
    degraded = evaluate_component_readiness(
        {"api": "HEALTHY", "database": "UNKNOWN"},
        required_components=["api", "database"],
    )
    assert degraded["status"] == "DEGRADED"
    blocked = evaluate_component_readiness(
        {"api": "HEALTHY", "database": "UNAVAILABLE"},
        required_components=["api", "database"],
    )
    assert blocked["status"] == "NOT_READY"
    missing = evaluate_component_readiness(
        {"api": "HEALTHY"}, required_components=["api", "database"]
    )
    assert missing["missing_required_components"] == ["database"]


def test_readiness_details_are_redacted_and_critical_flag_is_boolean():
    result = evaluate_component_readiness(
        {"provider": {"status": "DEGRADED", "critical": False, "detail": {"api_key": "secret-value"}}},
        required_components=["provider"],
    )
    assert result["components"]["provider"]["detail"]["api_key"] == "[REDACTED]"
    with pytest.raises(ValueError, match="boolean"):
        evaluate_component_readiness(
            {"api": {"status": "HEALTHY", "critical": "yes"}},
            required_components=["api"],
        )


def test_alert_evaluator_handles_firing_ok_and_missing_metrics_without_notifications():
    result = evaluate_alert_rules(
        {"api_error_rate": 0.12, "queue_depth": 4},
        [
            {"alert_id": "high-errors", "metric_name": "api_error_rate", "operator": "gt", "threshold": 0.1, "severity": "ERROR"},
            {"alert_id": "queue", "metric_name": "queue_depth", "operator": "gte", "threshold": 10},
            {"alert_id": "missing", "metric_name": "provider_latency", "operator": "gt", "threshold": 100},
        ],
    )
    assert result["firing_count"] == 1
    assert result["no_data_count"] == 1
    assert result["alerts"][0]["status"] == "FIRING"
    assert result["alerts"][1]["status"] == "OK"
    assert result["alerts"][2]["status"] == "NO_DATA"
    assert result["notification_delivery"] == "disabled"
    with pytest.raises(ValueError, match="unique"):
        evaluate_alert_rules({}, [
            {"alert_id": "dup", "metric_name": "x", "operator": "gt", "threshold": 1},
            {"alert_id": "dup", "metric_name": "y", "operator": "gt", "threshold": 1},
        ])
