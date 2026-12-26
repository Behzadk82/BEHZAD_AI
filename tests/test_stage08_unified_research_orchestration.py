from __future__ import annotations
from datetime import datetime, timedelta, timezone
import pytest
from src.core.research_orchestration import build_research_snapshot
from src.reporting.api_contract import ResearchResponseContractError, research_snapshot_response

def market_bars(count=8):
    start = datetime(2026, 1, 1, 9, tzinfo=timezone.utc)
    rows = []
    for index in range(count):
        close = 100.0 + index
        rows.append({
            "instrument_id": "INS-UNIFIED-1", "source_id": "authorized-fixture-source",
            "price_basis": "raw", "observed_at": (start + timedelta(days=index)).isoformat(),
            "open": close - 0.5, "high": close + 1.0, "low": close - 1.0,
            "close": close, "volume": 1000 + index,
        })
    return rows

def financial_records():
    return [{
        "instrument_id": "INS-UNIFIED-1", "source_id": "fixture-codal",
        "source_document_id": "doc-unified-1", "source_row_id": "row-unified-1",
        "concept": "revenue", "value": 2.5, "currency": "irr", "unit": "currency",
        "scale": 1000000, "frequency": "quarterly",
        "period_start": "2025-10-01", "period_end": "2025-12-31",
        "published_at": "2026-01-02T10:00:00+00:00",
        "received_at": "2026-01-02T10:05:00+00:00", "adjustment_status": "reported",
    }]

def test_unified_orchestration_joins_market_and_pit_fundamental_without_db():
    snapshot = build_research_snapshot(
        instrument_id="INS-UNIFIED-1", as_of="2026-01-09T12:00:00Z",
        title="Unified research fixture", bars=market_bars(),
        financial_records=financial_records(),
    )
    assert snapshot["status"] == "research_inputs_available"
    assert snapshot["research_input_gate"] == "STRUCTURALLY_VALIDATED_SOURCE_AUTHORIZATION_UNVERIFIED"
    assert snapshot["input_manifest"]["market_bar_count"] == 8
    assert snapshot["input_manifest"]["market_source_ids"] == ["authorized-fixture-source"]
    assert snapshot["coverage"]["available_components"] >= 2
    assert snapshot["order_execution"] is False
    assert snapshot["verification_status"] == "NOT_INDEPENDENTLY_VERIFIED"

def test_unified_orchestration_rejects_identity_and_future_bar_mismatch():
    rows = market_bars()
    rows[-1]["instrument_id"] = "OTHER"
    with pytest.raises(ValueError, match="identity mismatch"):
        build_research_snapshot(
            instrument_id="INS-UNIFIED-1", as_of="2026-01-09T12:00:00Z",
            title="bad identity", bars=rows,
        )
    with pytest.raises(ValueError, match="after the requested as_of"):
        build_research_snapshot(
            instrument_id="INS-UNIFIED-1", as_of="2026-01-07T12:00:00Z",
            title="future bar", bars=market_bars(),
        )

def test_unified_orchestration_rejects_naive_as_of_and_unpaired_events():
    with pytest.raises(ValueError, match="timezone"):
        build_research_snapshot(
            instrument_id="INS-UNIFIED-1", as_of="2026-01-09T12:00:00",
            title="naive cutoff", bars=market_bars(),
        )
    with pytest.raises(ValueError, match="supplied together"):
        build_research_snapshot(
            instrument_id="INS-UNIFIED-1", as_of="2026-01-09T12:00:00Z",
            title="unpaired event inputs", bars=market_bars(), events=[],
        )

def test_api_response_envelope_is_read_only_and_json_safe():
    snapshot = build_research_snapshot(
        instrument_id="INS-UNIFIED-1", as_of="2026-01-09T12:00:00Z",
        title="API fixture", bars=market_bars(), financial_records=financial_records(),
    )
    response = research_snapshot_response(snapshot)
    assert response["schema_version"] == "1.0"
    assert response["meta"]["read_only"] is True
    assert response["meta"]["order_execution"] is False

def test_api_response_rejects_execution_capability():
    invalid = {
        "schema_version": "1.0", "snapshot_id": "id", "instrument_id": "INS-1",
        "as_of": "2026-01-01T00:00:00Z", "report": {}, "coverage": {},
        "scope": "research_analysis_backtesting_and_paper_simulation_only",
        "order_execution": True,
    }
    with pytest.raises(ResearchResponseContractError, match="disable order execution"):
        research_snapshot_response(invalid)

def test_empty_or_stale_fundamental_features_do_not_pass_required_data_gate():
    snapshot = build_research_snapshot(
        instrument_id="INS-UNIFIED-1", as_of="2026-01-09T12:00:00Z",
        title="Stale fundamental fixture", bars=market_bars(),
        financial_records=financial_records(), max_fundamental_age_days=0,
    )
    assert snapshot["status"] == "partial_data"
    assert snapshot["fundamental_quality"]["feature_count"] == 0
    assert snapshot["fundamental_quality"]["stale_feature_count"] > 0
    assert "fundamental_features" in snapshot["coverage"]["missing_or_rejected_components"]
