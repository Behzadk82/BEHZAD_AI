import math
import pytest
from src.market_intelligence.events import overlapping_events, expectation_surprise, event_reaction

def test_event_tolerance_applies_and_subject_isolated():
    events = [
        {'event_id':'a','subject_key':'X','timestamp':'2026-01-01T10:00:00+00:00'},
        {'event_id':'b','subject_key':'X','timestamp':'2026-01-01T10:00:30+00:00'},
        {'event_id':'c','subject_key':'Y','timestamp':'2026-01-01T10:00:05+00:00'},
    ]
    assert len(overlapping_events(events, 30)) == 1
    assert overlapping_events(events, 29) == []

def test_event_timezones_normalize_to_utc():
    events = [
        {'event_id':'a','subject_key':'X','timestamp':'2026-01-01T10:00:00+02:00'},
        {'event_id':'b','subject_key':'X','timestamp':'2026-01-01T08:00:00Z'},
    ]
    assert len(overlapping_events(events, 0)) == 1

def test_event_metrics_reject_nonfinite():
    with pytest.raises(ValueError): expectation_surprise(1, math.inf)
    with pytest.raises(ValueError): event_reaction(math.nan, 10)

def test_mixed_timezone_awareness_is_rejected():
    events = [
        {'event_id':'a','timestamp':'2026-01-01T10:00:00'},
        {'event_id':'b','timestamp':'2026-01-01T10:00:00Z'},
    ]
    with pytest.raises(ValueError): overlapping_events(events, 0)
