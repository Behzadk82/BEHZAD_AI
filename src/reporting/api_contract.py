"""Stable JSON response contract for read-only research snapshot consumers."""
from __future__ import annotations
import json
from typing import Any

class ResearchResponseContractError(ValueError):
    pass

def research_snapshot_response(snapshot: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(snapshot, dict):
        raise ResearchResponseContractError("snapshot must be an object")
    required = ("schema_version", "snapshot_id", "instrument_id", "as_of", "report", "coverage")
    missing = [key for key in required if key not in snapshot]
    if missing:
        raise ResearchResponseContractError(f"snapshot is missing required fields: {missing}")
    if snapshot["schema_version"] != "1.0":
        raise ResearchResponseContractError("unsupported snapshot schema_version")
    if snapshot.get("order_execution") is not False:
        raise ResearchResponseContractError("research response must explicitly disable order execution")
    if snapshot.get("scope") != "research_analysis_backtesting_and_paper_simulation_only":
        raise ResearchResponseContractError("unsupported research response scope")
    envelope = {
        "schema_version": "1.0", "data": snapshot,
        "meta": {
            "resource": "research_snapshot", "read_only": True,
            "order_execution": False,
            "verification_status": snapshot.get("verification_status", "NOT_INDEPENDENTLY_VERIFIED"),
        },
    }
    try:
        json.dumps(envelope, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ResearchResponseContractError("snapshot must contain finite JSON-compatible values") from exc
    return envelope

__all__ = ["research_snapshot_response", "ResearchResponseContractError"]
