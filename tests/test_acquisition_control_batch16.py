import pytest

from src.data.acquisition_control import build_acquisition_control_plan
from src.data.checkpoints import CheckpointError, CheckpointLedger
from src.data.reconciliation import reconcile_ingestion_counts
from src.data.retry_policy import retry_decision
from src.data.scheduling import plan_source_schedule
from src.data.source_catalog import SourceDefinition


def definition(source_id="source-a", interval=1.0):
    return SourceDefinition(
        source_id=source_id, display_name=source_id,
        official_status="official", policy_status="approved",
        supported_domains=("daily_history",),
        base_urls=(f"https://{source_id}.example.test",),
        declared_timezone="UTC", freshness_sla_hours=24,
        max_requests_per_cycle=5, min_interval_seconds=interval,
        max_response_bytes=100000, max_records_per_cycle=1000,
    )


def test_checkpoint_advance_is_monotonic_versioned_and_idempotent():
    ledger = CheckpointLedger()
    first = ledger.advance(
        "source-a", "daily_history", cursor="cursor-10", sequence=10,
        cursor_time="2026-12-25T10:00:00+00:00",
        expected_version=0, payload_hash="a" * 64,
    )
    assert first["status"] == "advanced"
    assert first["version"] == 1
    unchanged = ledger.advance(
        "source-a", "daily_history", cursor="cursor-10", sequence=10,
        cursor_time="2026-12-25T10:00:00Z",
        expected_version=1, payload_hash="A" * 64,
    )
    assert unchanged["status"] == "unchanged"
    assert len(ledger.history("source-a", "daily_history")) == 1

    with pytest.raises(CheckpointError, match="rewind"):
        ledger.advance(
            "source-a", "daily_history", cursor="cursor-9", sequence=9,
            cursor_time="2026-12-25T09:59:00Z",
            expected_version=1, payload_hash="b" * 64,
        )
    with pytest.raises(CheckpointError, match="version_conflict"):
        ledger.advance(
            "source-a", "daily_history", cursor="cursor-11", sequence=11,
            cursor_time="2026-12-25T10:01:00Z",
            expected_version=0, payload_hash="b" * 64,
        )


def test_checkpoint_rejects_time_regression_and_invalid_cursor():
    ledger = CheckpointLedger()
    ledger.advance(
        "source-a", "daily_history", cursor=10, sequence=10,
        cursor_time="2026-12-25T10:00:00Z",
        expected_version=0, payload_hash="a" * 64,
    )
    with pytest.raises(CheckpointError, match="time_regression"):
        ledger.advance(
            "source-a", "daily_history", cursor=11, sequence=11,
            cursor_time="2026-12-25T09:00:00Z",
            expected_version=1, payload_hash="b" * 64,
        )
    with pytest.raises(CheckpointError, match="finite numeric"):
        ledger.advance(
            "source-a", "daily_history", cursor=float("nan"), sequence=11,
            cursor_time="2026-12-25T10:01:00Z",
            expected_version=1, payload_hash="b" * 64,
        )


def test_retry_policy_distinguishes_transient_permanent_and_retry_after():
    transient = retry_decision(
        attempt=1, max_attempts=3, http_status=503,
        base_delay_seconds=2, max_delay_seconds=10,
    )
    assert transient["retry"] is True
    assert transient["delay_seconds"] == 2

    capped = retry_decision(
        attempt=2, max_attempts=3, http_status=429,
        retry_after_seconds=60, max_delay_seconds=30,
    )
    assert capped["delay_seconds"] == 30
    assert capped["reason"] == "retry_after_capped"

    permanent = retry_decision(attempt=1, max_attempts=3, http_status=401)
    assert permanent["retry"] is False
    exhausted = retry_decision(attempt=3, max_attempts=3, network_error=True)
    assert exhausted["reason"] == "attempt_limit_reached"


def test_retry_policy_rejects_unbounded_or_invalid_attempt_inputs():
    with pytest.raises(ValueError):
        retry_decision(attempt=1, max_attempts=101, http_status=503)
    with pytest.raises(ValueError):
        retry_decision(attempt=1, max_attempts=3, network_error="yes")


def test_schedule_is_deterministic_and_does_not_make_network_calls():
    sources = [definition("source-a"), definition("source-b")]
    result = plan_source_schedule(
        sources,
        last_attempts={"source-a": "2026-12-25T10:00:00Z"},
        now="2026-12-25T10:00:02Z",
        max_due=1,
    )
    assert result["status"] == "planned"
    assert result["due_source_count"] == 1
    assert result["items"][0]["source_id"] == "source-a"
    assert result["network_calls"] == 0
    assert result["deferred_source_count"] == 1


def test_reconciliation_detects_capture_and_persistence_count_gaps():
    good = reconcile_ingestion_counts(
        captured=5, staged=4, quarantined=1,
        persisted=2, duplicates=1, failed=1, not_attempted=0,
    )
    assert good["status"] == "RECONCILED"
    assert good["records_dropped_silently"] is False
    bad = reconcile_ingestion_counts(
        captured=5, staged=3, quarantined=1,
        persisted=2, duplicates=0, failed=0, not_attempted=0,
    )
    assert bad["status"] == "DISCREPANCY"
    assert "capture_to_staging_count_mismatch" in bad["issues"]


def test_acquisition_control_plan_combines_schedule_retry_and_reconciliation():
    result = build_acquisition_control_plan(
        [definition()],
        now="2026-12-25T10:00:00Z",
        prior_failures={"source-a": {"attempt": 1, "http_status": 503}},
        max_attempts=3,
        reconciliation={
            "captured": 4, "staged": 4, "quarantined": 0,
            "persisted": 4, "duplicates": 0, "failed": 0, "not_attempted": 0,
        },
    )
    assert result["schedule"]["due_source_count"] == 1
    assert result["retry_plans"]["source-a"]["retry"] is True
    assert result["reconciliation"]["status"] == "RECONCILED"
    assert result["network_calls"] == 0
    assert result["database_writes"] == 0



def test_schedule_rejects_duplicate_source_definitions():
    with pytest.raises(ValueError, match="duplicate source"):
        plan_source_schedule(
            [definition("source-a"), definition("source-a")],
            now="2026-12-25T10:00:00Z",
        )
