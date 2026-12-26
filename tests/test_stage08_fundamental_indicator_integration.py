from __future__ import annotations

from datetime import datetime, timedelta, timezone

import math
import pytest

from src.fundamentals.analysis import (
    FundamentalAnalysisError,
    calculate_ratios,
    compare_peers,
)
from src.fundamentals.provenance import ProvenanceError, metric_provenance
from src.indicators.engine import (
    IndicatorInputError,
    sma,
    bollinger,
    stochastic,
    obv,
)
from src.indicators.market_data_adapter import calculate_market_indicator_snapshot


def make_bars(count=32):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    rows = []
    for index in range(count):
        close = 50.0 + index * 0.4
        rows.append({
            "instrument_id": "INDICATOR-TEST-1",
            "source_id": "fixture-source",
            "price_basis": "unadjusted",
            "observed_at": (start + timedelta(days=index)).isoformat(),
            "open": close * 0.999,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": 500.0 + index * 4,
        })
    return rows


def test_fundamental_ratios_reject_boolean_and_nonfinite_values():
    with pytest.raises(FundamentalAnalysisError, match="boolean"):
        calculate_ratios({"revenue": True})
    with pytest.raises(FundamentalAnalysisError, match="finite"):
        calculate_ratios({"revenue": math.inf})


def test_peer_comparison_includes_unit_scale_and_adjustment_semantics():
    target = {
        "currency": "IRR", "period_end": "2026-09-30",
        "frequency": "quarterly", "unit": "million",
        "scale": 1, "adjustment_status": "reported",
    }
    peers = [
        {**target, "company_id": "A", "revenue": 100},
        {**target, "company_id": "B", "unit": "thousand", "revenue": 100},
        {**target, "company_id": "C", "adjustment_status": "restated", "revenue": 100},
    ]
    result = compare_peers(target, peers)
    assert result["comparable_count"] == 1
    assert result["excluded_count"] == 2
    assert "unit" in result["peers"][1]["mismatch_fields"]
    assert "adjustment_status" in result["peers"][2]["mismatch_fields"]


def test_fundamental_metric_lineage_rejects_nonfinite_and_duplicate_source_ids():
    with pytest.raises(ProvenanceError, match="non-finite"):
        metric_provenance(
            metric_id="M-1", value=float("nan"), formula="a/b",
            inputs={"a": 1, "b": 2}, source_document_ids=["doc-1"],
            source_row_ids=["row-1"],
        )
    with pytest.raises(ProvenanceError, match="duplicate"):
        metric_provenance(
            metric_id="M-1", value=0.5, formula="a/b",
            inputs={"a": 1, "b": 2}, source_document_ids=["doc-1", "doc-1"],
            source_row_ids=["row-1"],
        )


def test_indicator_engine_rejects_boolean_and_invalid_parameter_values():
    with pytest.raises(IndicatorInputError, match="boolean"):
        sma([1, True, 3], 2)
    with pytest.raises(IndicatorInputError, match="positive integer"):
        sma([1, 2, 3], True)
    with pytest.raises(IndicatorInputError, match="finite positive"):
        bollinger([1, 2, 3], 2, float("nan"))
    with pytest.raises(IndicatorInputError, match="boolean"):
        obv([1, 2], [1, True])
    with pytest.raises(IndicatorInputError, match="OHLC relationship"):
        stochastic([3, 4], [1, 2], [4, 3], 2, 1)


def test_canonical_indicator_adapter_produces_point_in_time_snapshot():
    result = calculate_market_indicator_snapshot(make_bars(), timeframe="1d")
    assert result["instrument_id"] == "INDICATOR-TEST-1"
    assert result["source_ids"] == ["fixture-source"]
    assert result["timeframe"] == "1d"
    assert len(result["input_hash"]) == 64
    assert result["indicator_count"] >= 15
    assert result["available_indicator_count"] > 0
    assert result["trading_signal"] is None
    assert result["order_execution"] is False
    assert result["observed_at"] == make_bars()[-1]["observed_at"]


def test_canonical_indicator_adapter_requires_provenance_and_timeframe():
    with pytest.raises(ValueError, match="timeframe"):
        calculate_market_indicator_snapshot(make_bars(), timeframe=" ")
    bars = make_bars()
    bars[0]["instrument_id"] = ""
    with pytest.raises(ValueError, match="instrument_id"):
        calculate_market_indicator_snapshot(bars, timeframe="1d")
