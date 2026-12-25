"""Combined source policy, observed health and acquisition budget readiness."""
from __future__ import annotations

from .source_catalog import default_source_catalog, validate_source_definition
from .source_policy import evaluate_source_policy
from .source_health import assess_source_health
from .acquisition_budget import AcquisitionBudget


def assess_source_readiness(
    definition, requested_domain, endpoint, *,
    authorization_reference=None, terms_reviewed=False,
    operator_approved=False, unofficial_source_acknowledged=False,
    observations=None, now=None, budget=None,
):
    source = validate_source_definition(definition)
    policy = evaluate_source_policy(
        source, requested_domain, endpoint,
        authorization_reference=authorization_reference,
        terms_reviewed=terms_reviewed,
        operator_approved=operator_approved,
        unofficial_source_acknowledged=unofficial_source_acknowledged,
    )
    health = assess_source_health(
        observations or [], now=now,
        freshness_sla_hours=source.get("freshness_sla_hours"),
    )
    if isinstance(budget, AcquisitionBudget):
        budget_state = budget.snapshot()
        budget_available = budget_state["remaining_requests"] > 0 and budget_state["remaining_bytes"] > 0 and budget_state["remaining_records"] > 0
    elif isinstance(budget, dict):
        budget_state = dict(budget)
        budget_available = all(
            isinstance(budget_state.get(key), int)
            and not isinstance(budget_state.get(key), bool)
            and budget_state[key] > 0
            for key in ("remaining_requests", "remaining_bytes", "remaining_records")
        )
    else:
        budget_state = None
        budget_available = False

    reasons = list(policy["reasons"])
    if health["status"] != "healthy":
        reasons.append(f"source_health_{health['status']}")
    if not budget_available:
        reasons.append("acquisition_budget_unavailable")
    if not reasons:
        status = "READY"
    elif policy["status"] == "BLOCKED" or health["status"] in {"failed", "stale", "degraded"} or not budget_available:
        status = "BLOCKED"
    else:
        status = "AWAITING_REVIEW"
    return {
        "status": status,
        "source_id": source["source_id"],
        "policy": policy,
        "health": health,
        "budget": budget_state,
        "reasons": sorted(set(reasons)),
        "acquisition_allowed": status == "READY",
        "real_order_execution": False,
    }


__all__ = ["assess_source_readiness"]
