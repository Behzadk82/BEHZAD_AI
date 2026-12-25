import pytest

from src.data.acquisition_budget import AcquisitionBudget, AcquisitionBudgetError
from src.data.source_catalog import (
    SourceDefinition, default_source_catalog, validate_source_definition,
)
from src.data.source_health import assess_source_health
from src.data.source_policy import evaluate_source_policy
from src.data.source_readiness import assess_source_readiness


def approved_definition():
    return SourceDefinition(
        source_id="official-demo",
        display_name="Official Demo Feed",
        official_status="official",
        policy_status="approved",
        supported_domains=("daily_history",),
        base_urls=("https://data.example.test",),
        declared_timezone="Asia/Tehran",
        freshness_sla_hours=24.0,
        max_requests_per_cycle=20,
        min_interval_seconds=1.0,
        max_response_bytes=1024 * 1024,
        max_records_per_cycle=1000,
    )


def fresh_observations():
    return [{
        "status": "success",
        "latency_ms": 125,
        "fetched_at": "2026-12-25T10:00:00+00:00",
        "observed_at": "2026-12-25T10:00:00+00:00",
    }]


def budget_snapshot():
    return {
        "remaining_requests": 5,
        "remaining_bytes": 100000,
        "remaining_records": 1000,
    }


def test_default_catalog_keeps_unofficial_sources_awaiting_review():
    catalog = default_source_catalog()
    assert catalog["tsetmc_cdn_unofficial"].official_status == "unofficial"
    assert catalog["tsetmc_cdn_unofficial"].policy_status == "awaiting_review"
    assert catalog["codal_search_unofficial"].policy_status == "awaiting_review"
    with pytest.raises(ValueError):
        validate_source_definition({
            **catalog["tsetmc_cdn_unofficial"].as_dict(),
            "base_urls": ["http://unsafe.example.test"],
        })


def test_source_policy_requires_all_authorization_evidence():
    definition = approved_definition()
    blocked = evaluate_source_policy(
        definition, "daily_history", "https://data.example.test/history",
    )
    assert blocked["status"] == "AWAITING_REVIEW"
    assert "authorization_evidence_reference_missing" in blocked["reasons"]
    approved = evaluate_source_policy(
        definition, "daily_history", "https://data.example.test/history",
        authorization_reference="license-record-001",
        terms_reviewed=True, operator_approved=True,
    )
    assert approved["status"] == "APPROVED"
    assert approved["live_acquisition_allowed"] is True


def test_source_policy_blocks_unsupported_domain_and_unlisted_host():
    definition = approved_definition()
    domain = evaluate_source_policy(
        definition, "order_book", "https://data.example.test/book",
        authorization_reference="license-1", terms_reviewed=True,
        operator_approved=True,
    )
    assert domain["status"] == "BLOCKED"
    endpoint = evaluate_source_policy(
        definition, "daily_history", "https://other.example.test/history",
        authorization_reference="license-1", terms_reviewed=True,
        operator_approved=True,
    )
    assert endpoint["status"] == "BLOCKED"


def test_source_health_reports_freshness_success_rate_and_latency():
    healthy = assess_source_health(
        fresh_observations(), now="2026-12-25T11:00:00+00:00",
        freshness_sla_hours=24,
    )
    assert healthy["status"] == "healthy"
    assert healthy["success_rate"] == 1.0
    assert healthy["p50_latency_ms"] == 125
    assert healthy["freshness_hours"] == pytest.approx(1.0)

    degraded = assess_source_health([
        *fresh_observations(),
        {"status": "failed", "latency_ms": 200, "fetched_at": "2026-12-25T10:30:00+00:00"},
    ], now="2026-12-25T11:00:00+00:00", freshness_sla_hours=24)
    assert degraded["status"] == "degraded"
    assert degraded["success_rate"] == 0.5


def test_source_health_blocks_stale_or_missing_observations():
    stale = assess_source_health(
        fresh_observations(), now="2026-12-28T10:00:00+00:00",
        freshness_sla_hours=24,
    )
    assert stale["status"] == "stale"
    assert assess_source_health([])["status"] == "unknown"


def test_acquisition_budget_enforces_cycle_source_retry_and_payload_limits():
    budget = AcquisitionBudget(
        max_requests=3, max_bytes=1000, max_records=10,
        per_source_max_requests=2, max_retries=1,
    )
    budget.reserve_request("source-a")
    budget.reserve_request("source-a", retry=True)
    with pytest.raises(AcquisitionBudgetError, match="source_request_budget_exhausted"):
        budget.reserve_request("source-a")
    budget.reserve_request("source-b")
    with pytest.raises(AcquisitionBudgetError, match="cycle_request_budget_exhausted"):
        budget.reserve_request("source-c")
    with pytest.raises(AcquisitionBudgetError, match="cycle_byte_budget_exhausted"):
        budget.record_response(response_bytes=1001, record_count=1)


def test_source_readiness_requires_policy_health_and_budget():
    definition = approved_definition()
    ready = assess_source_readiness(
        definition, "daily_history", "https://data.example.test/history",
        authorization_reference="license-record-001",
        terms_reviewed=True, operator_approved=True,
        observations=fresh_observations(),
        now="2026-12-25T11:00:00+00:00", budget=budget_snapshot(),
    )
    assert ready["status"] == "READY"
    assert ready["acquisition_allowed"] is True
    assert ready["real_order_execution"] is False

    no_budget = assess_source_readiness(
        definition, "daily_history", "https://data.example.test/history",
        authorization_reference="license-record-001",
        terms_reviewed=True, operator_approved=True,
        observations=fresh_observations(),
        now="2026-12-25T11:00:00+00:00",
    )
    assert no_budget["status"] == "BLOCKED"
    assert "acquisition_budget_unavailable" in no_budget["reasons"]



def test_unofficial_source_requires_explicit_acknowledgement():
    definition = SourceDefinition(
        source_id="unofficial-demo", display_name="Unofficial Demo",
        official_status="unofficial", policy_status="approved",
        supported_domains=("daily_history",),
        base_urls=("https://data.example.test",),
        declared_timezone=None, freshness_sla_hours=24.0,
        max_requests_per_cycle=5, min_interval_seconds=1.0,
        max_response_bytes=1024, max_records_per_cycle=100,
    )
    without_ack = evaluate_source_policy(
        definition, "daily_history", "https://data.example.test/history",
        authorization_reference="license-1", terms_reviewed=True,
        operator_approved=True,
    )
    assert without_ack["status"] == "AWAITING_REVIEW"
    assert "unofficial_source_acknowledgement_missing" in without_ack["reasons"]
    with_ack = evaluate_source_policy(
        definition, "daily_history", "https://data.example.test/history",
        authorization_reference="license-1", terms_reviewed=True,
        operator_approved=True, unofficial_source_acknowledged=True,
    )
    assert with_ack["status"] == "APPROVED"


def test_readiness_blocks_degraded_source_even_with_policy_and_budget():
    definition = approved_definition()
    observations = [
        *fresh_observations(),
        {"status": "failed", "fetched_at": "2026-12-25T10:30:00+00:00"},
    ]
    result = assess_source_readiness(
        definition, "daily_history", "https://data.example.test/history",
        authorization_reference="license-record-001",
        terms_reviewed=True, operator_approved=True,
        observations=observations,
        now="2026-12-25T11:00:00+00:00", budget=budget_snapshot(),
    )
    assert result["health"]["status"] == "degraded"
    assert result["status"] == "BLOCKED"
    assert result["acquisition_allowed"] is False



def test_source_catalog_rejects_non_finite_freshness_sla():
    definition = approved_definition().as_dict()
    definition["freshness_sla_hours"] = float("nan")
    with pytest.raises(ValueError, match="freshness_sla_hours"):
        validate_source_definition(definition)
