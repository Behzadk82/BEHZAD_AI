from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.fundamentals.normalization import (
    FinancialNormalizationError,
    normalize_financial_record,
)
from src.fundamentals.point_in_time import (
    select_point_in_time_records,
    build_point_in_time_features,
)
from src.market_intelligence.event_study import event_study_by_timestamp
from src.reporting.research_bundle import build_integrated_research_report


def financial_record(
    *,
    concept="revenue",
    value=2.5,
    published_at="2026-03-01T10:00:00+00:00",
    received_at="2026-03-01T10:10:00+00:00",
    adjustment_status="reported",
    source_row_id="row-1",
    source_document_id="doc-1",
):
    return {
        "instrument_id": "PIT-INS-1",
        "source_id": "codal-fixture",
        "source_document_id": source_document_id,
        "source_row_id": source_row_id,
        "concept": concept,
        "value": value,
        "currency": "irr",
        "unit": "currency",
        "scale": 1000000,
        "frequency": "quarterly",
        "period_start": "2026-01-01",
        "period_end": "2026-03-31",
        "published_at": published_at,
        "received_at": received_at,
        "adjustment_status": adjustment_status,
    }


def test_financial_normalization_preserves_units_and_uses_actual_availability():
    result = normalize_financial_record(financial_record())
    assert result["normalized_value"] == 2_500_000
    assert result["currency"] == "IRR"
    assert result["unit"] == "currency"
    assert result["original_scale"] == 1_000_000
    assert result["currency_conversion"] == "not_performed"
    assert result["available_at"] == "2026-03-01T10:10:00+00:00"
    assert result["raw_record"]["value"] == 2.5


def test_financial_normalization_rejects_ambiguous_units_scale_and_booleans():
    record = financial_record(value=True)
    with pytest.raises(FinancialNormalizationError, match="boolean"):
        normalize_financial_record(record)
    record = financial_record()
    record["scale"] = True
    with pytest.raises(FinancialNormalizationError, match="scale"):
        normalize_financial_record(record)
    record = financial_record()
    record["published_at"] = "2026-03-01T10:00:00"
    with pytest.raises(FinancialNormalizationError, match="timezone"):
        normalize_financial_record(record)


def test_point_in_time_selector_excludes_future_and_selects_latest_restatement():
    original = financial_record()
    restated = financial_record(
        value=3.0,
        published_at="2026-04-01T10:00:00+00:00",
        received_at="2026-04-01T10:05:00+00:00",
        adjustment_status="restated",
        source_row_id="row-2",
        source_document_id="doc-2",
    )
    future = financial_record(
        value=4.0,
        published_at="2026-05-01T10:00:00+00:00",
        received_at="2026-05-01T10:05:00+00:00",
        source_row_id="row-3",
        source_document_id="doc-3",
    )
    result = select_point_in_time_records(
        [original, restated, future],
        as_of="2026-04-15T00:00:00Z",
        instrument_id="PIT-INS-1",
    )
    assert result["selected_count"] == 1
    assert result["selected_records"][0]["normalized_value"] == 3_000_000
    assert result["selected_records"][0]["adjustment_status"] == "restated"
    assert result["excluded_future_source_rows"] == ["row-3"]
    assert result["superseded_source_rows"] == ["row-1"]
    assert result["point_in_time_guard"] is True


def test_point_in_time_features_keep_latest_available_and_mark_stale():
    records = [
        financial_record(),
        financial_record(
            concept="net_income", value=0.4,
            source_row_id="row-net", source_document_id="doc-net",
        ),
    ]
    result = build_point_in_time_features(
        records,
        as_of="2026-03-10T00:00:00Z",
        instrument_id="PIT-INS-1",
        max_age_days=2,
    )
    assert result["feature_count"] == 0
    assert len(result["stale_features"]) == 2
    fresh = build_point_in_time_features(
        records,
        as_of="2026-03-01T10:11:00Z",
        instrument_id="PIT-INS-1",
    )
    assert fresh["feature_count"] == 2
    assert all(value > 0 for value in fresh["features"].values())
    assert all("source_document_id" in item for item in fresh["feature_metadata"].values())


def test_timestamp_aligned_event_study_uses_first_observation_after_event():
    start = datetime(2026, 1, 1, 9, tzinfo=timezone.utc)
    observations = [
        {
            "observed_at": (start + timedelta(days=index)).isoformat(),
            "asset_return": 0.02,
            "benchmark_return": 0.01,
        }
        for index in range(6)
    ]
    result = event_study_by_timestamp(
        observations,
        [{"event_id": "event-1", "timestamp": "2026-01-03T12:00:00+00:00"}],
        instrument_id="PIT-INS-1",
        before=2,
        after=1,
    )
    item = result["results"][0]
    assert item["matched_observation_index"] == 3
    assert item["alignment_policy"] == "first_observation_at_or_after_event"
    assert item["car"] == pytest.approx(0.03)
    assert item["status"] == "complete"


def test_timestamp_aligned_event_study_rejects_naive_time_and_future_unmatched():
    observations = [{
        "observed_at": "2026-01-01T09:00:00+00:00",
        "asset_return": 0.01,
        "benchmark_return": 0.0,
    }]
    with pytest.raises(ValueError, match="timezone"):
        event_study_by_timestamp(
            observations, [{"event_id": "bad", "timestamp": "2026-01-01T10:00:00"}],
            instrument_id="PIT-INS-1",
        )
    result = event_study_by_timestamp(
        observations, [{"event_id": "late", "timestamp": "2026-01-02T10:00:00Z"}],
        instrument_id="PIT-INS-1",
    )
    assert result["results"][0]["status"] == "no_market_observation_after_event"
    assert result["results"][0]["car"] is None


def test_integrated_report_keeps_missing_and_identity_mismatch_explicit():
    market = {
        "instrument_id": "PIT-INS-1",
        "source_ids": ["tsetmc-fixture"],
        "observed_at": "2026-04-01T10:00:00+00:00",
        "input_hash": "a" * 64,
    }
    fundamentals = build_point_in_time_features(
        [financial_record()],
        as_of="2026-03-10T00:00:00Z",
        instrument_id="PIT-INS-1",
    )
    model = {
        "evaluation_scope": "out_of_sample_chronological_holdout",
        "split": {"leakage_guard": True},
        "metrics": {"mae": 0.01},
    }
    event = {
        "instrument_id": "PIT-INS-1",
        "results": [{"event_id": "e1", "car": 0.02}],
    }
    result = build_integrated_research_report(
        instrument_id="PIT-INS-1",
        as_of="2026-04-02T00:00:00Z",
        title="Research snapshot",
        market_snapshot=market,
        fundamental_snapshot=fundamentals,
        model_evaluation=model,
        event_study_snapshot=event,
    )
    assert result["coverage"]["available_components"] == 4
    assert result["report"]["metadata"]["order_execution"] is False
    assert result["verification_status"] == "NOT_INDEPENDENTLY_VERIFIED"
    mismatch = build_integrated_research_report(
        instrument_id="PIT-INS-1",
        as_of="2026-04-02T00:00:00Z",
        title="Research snapshot",
        market_snapshot={"instrument_id": "OTHER"},
    )
    assert mismatch["coverage"]["missing_or_rejected_components"] == [
        "market_indicators", "fundamental_features", "model_evaluation", "event_study"
    ]
