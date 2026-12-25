"""Fail-closed source permission and semantic policy evaluation."""
from __future__ import annotations

from urllib.parse import urlsplit

from .source_catalog import validate_source_definition


def evaluate_source_policy(
    definition, requested_domain, endpoint, *,
    authorization_reference=None, terms_reviewed=False,
    operator_approved=False, unofficial_source_acknowledged=False,
):
    source = validate_source_definition(definition)
    reasons = []
    if requested_domain not in source["supported_domains"]:
        reasons.append("requested_data_domain_not_supported")
    if source["policy_status"] == "blocked":
        reasons.append("source_policy_blocked")
    if source["policy_status"] != "approved":
        reasons.append("source_catalog_not_approved")
    if not isinstance(authorization_reference, str) or not authorization_reference.strip():
        reasons.append("authorization_evidence_reference_missing")
    if terms_reviewed is not True:
        reasons.append("terms_and_conditions_not_reviewed")
    if operator_approved is not True:
        reasons.append("explicit_operator_approval_missing")
    if source["official_status"] != "official" and unofficial_source_acknowledged is not True:
        reasons.append("unofficial_source_acknowledgement_missing")
    parsed = urlsplit(str(endpoint or ""))
    allowed_hosts = {
        urlsplit(url).hostname.lower() for url in source["base_urls"]
    }
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme != "https" or host not in allowed_hosts
        or parsed.username or parsed.password or parsed.query or parsed.fragment
    ):
        reasons.append("endpoint_host_not_allowlisted")
    hard_blocks = {
        "requested_data_domain_not_supported", "source_policy_blocked",
        "endpoint_host_not_allowlisted",
    }
    status = "APPROVED" if not reasons else (
        "BLOCKED" if hard_blocks.intersection(reasons) else "AWAITING_REVIEW"
    )
    return {
        "status": status,
        "source_id": source["source_id"],
        "requested_domain": requested_domain,
        "endpoint_host": host or None,
        "reasons": reasons,
        "authorization_reference": authorization_reference if isinstance(authorization_reference, str) else None,
        "live_acquisition_allowed": status == "APPROVED",
        "real_order_execution": False,
    }


__all__ = ["evaluate_source_policy"]
