"""Pure acquisition control plan combining schedule, retry and reconciliation."""
from __future__ import annotations

from .scheduling import plan_source_schedule
from .retry_policy import retry_decision
from .reconciliation import reconcile_ingestion_counts


def build_acquisition_control_plan(
    definitions, *, last_attempts=None, now=None, max_due=20,
    prior_failures=None, max_attempts=3, reconciliation=None,
):
    schedule = plan_source_schedule(
        definitions, last_attempts=last_attempts, now=now, max_due=max_due
    )
    retry_plans = {}
    if prior_failures is not None and not isinstance(prior_failures, dict):
        raise ValueError("prior_failures must be a mapping")
    for source_id, failure in (prior_failures or {}).items():
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("prior_failures keys must be non-empty source IDs")
        if not isinstance(failure, dict):
            raise ValueError(f"prior_failures.{source_id} must be a mapping")
        retry_plans[source_id] = retry_decision(
            attempt=failure.get("attempt", 1),
            max_attempts=max_attempts,
            http_status=failure.get("http_status"),
            network_error=failure.get("network_error", False),
            retry_after_seconds=failure.get("retry_after_seconds"),
        )
    reconciliation_result = (
        reconcile_ingestion_counts(**reconciliation)
        if reconciliation is not None else None
    )
    return {
        "schedule": schedule,
        "retry_plans": retry_plans,
        "reconciliation": reconciliation_result,
        "network_calls": 0,
        "database_writes": 0,
        "order_execution": False,
    }


__all__ = ["build_acquisition_control_plan"]
