"""Stage 12 event-driven analysis gaps: event windows, abnormal returns and the
aggregate event effect summary.

Targets with no test reference: `event_window`, `abnormal_returns`,
`cumulative_abnormal_return`, `event_effect_summary`. All inputs are explicit
return series so every expectation is recomputed by hand in the test.
"""

from __future__ import annotations

import pytest

from src.market_intelligence.events import (
    abnormal_returns,
    cumulative_abnormal_return,
    event_effect_summary,
    event_window,
)


def test_event_window_clips_at_the_series_boundaries():
    window = event_window([1, 2, 3, 4, 5], 0, before=2, after=2)

    assert window == {"start_index": 0, "end_index": 2, "observations": [1, 2, 3]}

    tail = event_window([1, 2, 3, 4, 5], 4, before=1, after=1)
    assert tail == {"start_index": 3, "end_index": 4, "observations": [4, 5]}


def test_event_window_honours_zero_length_sides():
    window = event_window([1, 2, 3], 1, before=0, after=0)

    assert window == {"start_index": 1, "end_index": 1, "observations": [2]}


def test_event_window_rejects_invalid_index_and_negative_lengths():
    with pytest.raises(ValueError, match="event_index out of range"):
        event_window([1, 2, 3], 3)
    with pytest.raises(ValueError, match="window lengths must be non-negative"):
        event_window([1, 2, 3], 1, before=-1)
    with pytest.raises(ValueError, match="window lengths must be non-negative"):
        event_window([1, 2, 3], 1, after=-1)


def test_abnormal_returns_subtract_the_benchmark_elementwise():
    assert abnormal_returns([0.05, 0.02, -0.01], [0.01, 0.02, 0.00]) == pytest.approx(
        [0.04, 0.0, -0.01]
    )
    with pytest.raises(ValueError, match="matching non-empty return series"):
        abnormal_returns([0.1], [])
    with pytest.raises(ValueError, match="matching non-empty return series"):
        abnormal_returns([0.1, 0.2], [0.1])
    with pytest.raises(ValueError, match="asset_return must be finite"):
        abnormal_returns([float("inf")], [0.0])


def test_cumulative_abnormal_return_sums_the_abnormal_series():
    assert cumulative_abnormal_return([0.05, 0.02], [0.01, 0.01]) == pytest.approx(0.05)


def test_event_effect_summary_aggregates_car_values():
    summary = event_effect_summary([{"car": 0.02}, {"car": -0.01}, {"car": 0.03}])

    assert summary["count"] == 3
    assert summary["mean_car"] == pytest.approx(0.04 / 3)
    assert summary["positive_ratio"] == pytest.approx(2 / 3)


def test_event_effect_summary_reports_empty_study_without_a_mean():
    assert event_effect_summary([]) == {
        "count": 0,
        "mean_car": None,
        "positive_ratio": None,
    }


def test_event_effect_summary_rejects_non_finite_car():
    with pytest.raises(ValueError, match="car must be finite"):
        event_effect_summary([{"car": float("nan")}])
    with pytest.raises(ValueError, match="car must be numeric"):
        event_effect_summary([{"car": "abc"}])
