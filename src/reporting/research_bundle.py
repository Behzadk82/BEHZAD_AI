"""Integrated, provenance-aware research report assembly."""
from __future__ import annotations

from datetime import datetime, timezone

from .engine import build_report


def _aware_as_of(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("as_of must be a timezone-aware ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("as_of must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("as_of must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat()


def _component(name, payload, instrument_id):
    if payload is None:
        return {"status": "awaiting_data", "payload": None, "issues": [f"{name}_not_supplied"]}
    if not isinstance(payload, dict):
        return {"status": "invalid_payload", "payload": None, "issues": [f"{name}_must_be_object"]}
    found_id = payload.get("instrument_id")
    if found_id is None and isinstance(payload.get("dataset"), dict):
        found_id = payload["dataset"].get("instrument_id")
    if found_id is not None and found_id != instrument_id:
        return {
            "status": "identity_mismatch",
            "payload": None,
            "issues": [f"{name}_instrument_id_mismatch"],
        }
    return {"status": "available", "payload": payload, "issues": []}


def build_integrated_research_report(
    *,
    instrument_id,
    as_of,
    title,
    market_snapshot=None,
    fundamental_snapshot=None,
    model_evaluation=None,
    event_study_snapshot=None,
    model_explainability=None,
):
    if not isinstance(instrument_id, str) or not instrument_id.strip():
        raise ValueError("instrument_id must be a stable non-empty identity")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")
    cutoff = _aware_as_of(as_of)
    instrument_id = instrument_id.strip()

    sections = {
        "market_indicators": _component("market_indicators", market_snapshot, instrument_id),
        "fundamental_features": _component("fundamental_features", fundamental_snapshot, instrument_id),
    }
    model_section = _component("model_evaluation", model_evaluation, instrument_id)
    if model_section["status"] == "available":
        evaluation = model_section["payload"]
        split = evaluation.get("split")
        leakage_ok = (
            split.get("leakage_guard") is True
            if isinstance(split, dict)
            else evaluation.get("leakage_guard") is True
        )
        if (
            evaluation.get("evaluation_scope") != "out_of_sample_chronological_holdout"
            or not leakage_ok
        ):
            model_section["status"] = "not_oos_accepted"
            model_section["issues"].append("model_evaluation_requires_chronological_oos_and_leakage_guard")
    sections["model_evaluation"] = model_section
    sections["event_study"] = _component("event_study", event_study_snapshot, instrument_id)
    if model_explainability is not None:
        sections["model_explainability"] = _component(
            "model_explainability", model_explainability, instrument_id
        )
        explanation = sections["model_explainability"]
        if explanation["status"] == "available":
            interpretation = explanation["payload"].get("interpretation", "")
            if "not causal" not in str(interpretation).lower():
                explanation["status"] = "limited_interpretation"
                explanation["issues"].append("feature_importance_must_be_labeled_non_causal")

    available = sum(section["status"] == "available" for section in sections.values())
    sources = []
    if sections["market_indicators"]["status"] == "available":
        snapshot = sections["market_indicators"]["payload"]
        source_ids = snapshot.get("source_ids", [])
        if source_ids is None:
            source_ids = []
        if isinstance(source_ids, str) or not isinstance(source_ids, (list, tuple)):
            sections["market_indicators"]["issues"].append(
                "market_indicators_source_ids_must_be_a_list"
            )
            source_ids = []
        for source_id in source_ids:
            if isinstance(source_id, str) and source_id.strip():
                sources.append({
                    "source_id": source_id,
                    "reference": snapshot.get("input_hash"),
                    "source_status": "provided_by_market_snapshot",
                })
    if sections["fundamental_features"]["status"] == "available":
        fundamental = sections["fundamental_features"]["payload"]
        feature_metadata = fundamental.get("feature_metadata", {})
        if not isinstance(feature_metadata, dict):
            sections["fundamental_features"]["issues"].append(
                "fundamental_features_feature_metadata_must_be_an_object"
            )
            feature_metadata = {}
        skipped_source = False
        for details in feature_metadata.values():
            if not isinstance(details, dict):
                continue
            source_id = details.get("source_id")
            if not isinstance(source_id, str) or not source_id.strip():
                skipped_source = True
                continue
            sources.append({
                "source_id": source_id,
                "reference": details.get("source_document_id"),
                "source_row_id": details.get("source_row_id"),
                "source_status": "provided_by_point_in_time_fundamental_feature",
            })
        if skipped_source:
            sections["fundamental_features"]["issues"].append(
                "fundamental_features_source_id_missing"
            )
    deduplicated = []
    for source in sources:
        if source not in deduplicated:
            deduplicated.append(source)
    sources = deduplicated
    issues = [
        issue
        for section in sections.values()
        for issue in section["issues"]
    ]

    report = build_report(
        "19.2.7",
        title.strip(),
        sections,
        sources=sources,
        metadata={
            "instrument_id": instrument_id,
            "as_of": cutoff,
            "available_component_count": available,
            "component_count": len(sections),
            "coverage_ratio": available / len(sections),
            "consistency_issues": issues,
            "report_scope": "research_and_analysis_only",
            "investment_recommendation": False,
            "order_execution": False,
        },
    )
    return {
        "report": report,
        "coverage": {
            "available_components": available,
            "total_components": len(sections),
            "missing_or_rejected_components": [
                name for name, section in sections.items()
                if section["status"] != "available"
            ],
            "consistency_issues": issues,
        },
        "verification_status": "NOT_INDEPENDENTLY_VERIFIED",
        "missing_data_policy": "Missing or inconsistent components remain explicit; no values are fabricated.",
    }


__all__ = ["build_integrated_research_report"]
