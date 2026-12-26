"""Unified, source-aware orchestration of market, fundamental, event and AI research."""
from __future__ import annotations
import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from src.core.research_contracts import (
    ResearchInputError, parse_aware_timestamp, validate_market_bars,
    validate_optional_identity, validate_research_identity,
)

def build_research_snapshot(
    *, instrument_id: str, as_of: str, title: str, bars,
    financial_records=None, event_observations=None, events=None,
    model_evaluation=None, model_explainability=None, timeframe: str = "1d",
    max_fundamental_age_days: int | None = None,
    event_before: int = 5, event_after: int = 5,
) -> dict[str, Any]:
    """Build a unified research snapshot without database or network access."""
    identity = validate_research_identity(instrument_id)
    cutoff = parse_aware_timestamp(as_of, "as_of").isoformat()
    if not isinstance(title, str) or not title.strip():
        raise ResearchInputError("title must be a non-empty string")
    if not isinstance(timeframe, str) or not timeframe.strip():
        raise ResearchInputError("timeframe must be a non-empty explicit value")
    if max_fundamental_age_days is not None and (
        isinstance(max_fundamental_age_days, bool)
        or not isinstance(max_fundamental_age_days, int)
        or max_fundamental_age_days < 0
    ):
        raise ResearchInputError("max_fundamental_age_days must be a non-negative integer")
    market_bars = validate_market_bars(bars, instrument_id=identity, as_of=cutoff)

    from src.indicators.market_data_adapter import calculate_market_indicator_snapshot
    from src.fundamentals.point_in_time import build_point_in_time_features
    from src.reporting.research_bundle import build_integrated_research_report

    market = calculate_market_indicator_snapshot(market_bars, timeframe=timeframe)
    if market.get("instrument_id") != identity:
        raise ResearchInputError("indicator adapter returned a different instrument identity")

    fundamental = None
    financial_rows = [] if financial_records is None else list(financial_records)
    if financial_rows:
        fundamental = build_point_in_time_features(
            financial_rows, as_of=cutoff, instrument_id=identity,
            max_age_days=max_fundamental_age_days,
        )
        if fundamental.get("instrument_id") != identity:
            raise ResearchInputError("fundamental adapter returned a different instrument identity")

    event_snapshot = None
    if (event_observations is None) != (events is None):
        raise ResearchInputError("event_observations and events must be supplied together")
    if event_observations is not None:
        from src.market_intelligence.event_study import event_study_by_timestamp
        observations, event_rows = list(event_observations), list(events)
        cutoff_dt = parse_aware_timestamp(cutoff, "as_of")
        for index, row in enumerate(observations):
            if not isinstance(row, dict):
                raise ResearchInputError(f"event_observations[{index}] must be an object")
            observed = parse_aware_timestamp(row.get("observed_at"), f"event_observations[{index}].observed_at")
            if observed > cutoff_dt:
                raise ResearchInputError(f"event_observations[{index}] is after as_of")
            if row.get("instrument_id") not in (None, identity):
                raise ResearchInputError(f"event_observations[{index}] instrument identity mismatch")
        for index, event in enumerate(event_rows):
            if not isinstance(event, dict):
                raise ResearchInputError(f"events[{index}] must be an object")
            event_time = parse_aware_timestamp(event.get("timestamp"), f"events[{index}].timestamp")
            if event_time > cutoff_dt:
                raise ResearchInputError(f"events[{index}] is after as_of")
            if event.get("instrument_id") not in (None, identity):
                raise ResearchInputError(f"events[{index}] instrument identity mismatch")
        event_snapshot = event_study_by_timestamp(
            observations, event_rows, instrument_id=identity,
            before=event_before, after=event_after,
        )

    evaluation = validate_optional_identity(model_evaluation, instrument_id=identity, field="model_evaluation")
    explainability = validate_optional_identity(model_explainability, instrument_id=identity, field="model_explainability")
    fundamental_for_report = (
        fundamental
        if fundamental is not None and fundamental.get("feature_count", 0) > 0
        else None
    )
    assembled = build_integrated_research_report(
        instrument_id=identity, as_of=cutoff, title=title.strip(),
        market_snapshot=market, fundamental_snapshot=fundamental_for_report,
        model_evaluation=evaluation, event_study_snapshot=event_snapshot,
        model_explainability=explainability,
    )
    input_manifest = {
        "instrument_id": identity, "as_of": cutoff,
        "market_bar_count": len(market_bars),
        "market_source_ids": market.get("source_ids", []),
        "market_input_hash": market.get("input_hash"),
        "fundamental_source_ids": sorted({
            item.get("source_id") for item in (fundamental or {}).get("feature_metadata", {}).values()
            if item.get("source_id")
        }),
        "fundamental_source_document_ids": sorted({
            item.get("source_document_id") for item in (fundamental or {}).get("feature_metadata", {}).values()
            if item.get("source_document_id")
        }),
        "event_count": (event_snapshot or {}).get("event_count", 0),
        "model_dataset_hash": (
            evaluation.get("dataset", {}).get("dataset_hash")
            if isinstance(evaluation, dict) and isinstance(evaluation.get("dataset"), dict) else None
        ),
    }
    manifest_hash = hashlib.sha256(json.dumps(
        input_manifest, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")).hexdigest()
    sections = assembled["report"]["sections"]
    required_available = (
        sections["market_indicators"]["status"] == "available"
        and sections["fundamental_features"]["status"] == "available"
    )
    return {
        "schema_version": "1.0", "snapshot_id": manifest_hash,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "instrument_id": identity, "as_of": cutoff,
        "scope": "research_analysis_backtesting_and_paper_simulation_only",
        "status": "research_inputs_available" if required_available else "partial_data",
        "research_input_gate": (
            "STRUCTURALLY_VALIDATED_SOURCE_AUTHORIZATION_UNVERIFIED"
            if required_available else "INCOMPLETE_REQUIRED_DATA"
        ),
        "input_manifest": input_manifest,
        "fundamental_quality": {
            "source_status": (fundamental or {}).get("source_status", "not_supplied"),
            "feature_count": (fundamental or {}).get("feature_count", 0),
            "stale_feature_count": len((fundamental or {}).get("stale_features", [])),
            "future_record_count": len((fundamental or {}).get("future_records_excluded", [])),
            "conflict_count": len((fundamental or {}).get("conflicts", [])),
        },
        "report": assembled["report"],
        "coverage": assembled["coverage"],
        "verification_status": "NOT_INDEPENDENTLY_VERIFIED",
        "limitations": [
            "Source authorization, licensing and market semantics require independent acceptance.",
            "No operational database is read or modified by this orchestration path.",
            "No live orders, brokerage connections or exchange execution are supported.",
            "Order-book and DOM metrics are not inferred from OHLCV bars.",
        ],
        "order_execution": False,
    }

__all__ = ["build_research_snapshot"]
