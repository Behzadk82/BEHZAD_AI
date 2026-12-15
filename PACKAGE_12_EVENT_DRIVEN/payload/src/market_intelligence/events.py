"""Event registry and event-study calculations."""
from datetime import datetime, timezone
import math

def _finite_number(value, name):
    if isinstance(value, bool):
        raise TypeError(f"{name} must be numeric")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number

def _event_datetime(value):
    if isinstance(value, datetime):
        parsed = value
    else:
        text = str(value).strip()
        if not text:
            raise ValueError("event timestamp is empty")
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"invalid ISO-8601 event timestamp: {text}") from exc
    return parsed

def _comparable_event_times(left, right):
    a, b = _event_datetime(left), _event_datetime(right)
    if (a.tzinfo is None) != (b.tzinfo is None):
        raise ValueError("cannot compare timezone-aware and timezone-naive timestamps")
    if a.tzinfo is not None:
        a = a.astimezone(timezone.utc)
        b = b.astimezone(timezone.utc)
    return a, b


EVENT_TYPES = {
    "quarterly_report", "monthly_report", "general_assembly",
    "capital_increase", "dividend", "management_change",
    "new_contract", "tender", "auction", "material_disclosure",
    "trading_halt", "reopening", "ipo", "regulation_change",
    "government_policy", "industry_news", "global_event", "other"
}


def normalize_event(event):
    if not event.get("event_id") or not event.get("timestamp"):
        raise ValueError("event_id and timestamp are required")

    kind = event.get("event_type", "other")

    if kind not in EVENT_TYPES:
        kind = "other"

    return {
        "event_id": str(event["event_id"]),
        "subject_key": str(event.get("subject_key", "MARKET")),
        "event_type": kind,
        "timestamp": str(event["timestamp"]),
        "title": str(event.get("title", "")),
        "source": event.get("source"),
        "source_quality": event.get("source_quality", "unknown"),
        "expected_value": event.get("expected_value"),
        "actual_value": event.get("actual_value"),
        "metadata": event.get("metadata", {})
    }


def classify_event(title):
    text = str(title).lower()

    rules = {
        "quarterly_report": ["quarterly", "فصلی", "سه ماهه"],
        "monthly_report": ["monthly", "ماهانه"],
        "general_assembly": ["assembly", "مجمع"],
        "capital_increase": ["capital increase", "افزایش سرمایه"],
        "dividend": ["dividend", "سود تقسیمی", "تقسیم سود"],
        "management_change": ["ceo", "مدیرعامل", "تغییر مدیر"],
        "new_contract": ["contract", "قرارداد"],
        "tender": ["tender", "مناقصه"],
        "auction": ["مزایده", "auction"],
        "material_disclosure": ["material disclosure", "افشای اطلاعات"],
        "trading_halt": ["halt", "توقف نماد"],
        "reopening": ["reopening", "بازگشایی"],
        "ipo": ["ipo", "عرضه اولیه"],
        "regulation_change": ["regulation", "مصوبه", "قانون"],
        "government_policy": ["government policy", "سیاست دولت"],
        "industry_news": ["industry", "صنعت"],
        "global_event": ["global", "جهانی"]
    }

    hits = [
        key for key, terms in rules.items()
        if any(term in text for term in terms)
    ]

    return hits or ["other"]


def expectation_surprise(expected, actual):
    if expected is None or actual is None:
        return {
            "surprise": None,
            "relative_surprise": None
        }

    e = _finite_number(expected, "expected")
    a = _finite_number(actual, "actual")

    return {
        "surprise": a-e,
        "relative_surprise": None if e == 0 else (a-e)/abs(e)
    }


def event_window(observations, event_index, before=5, after=5):
    if not 0 <= event_index < len(observations):
        raise ValueError("event_index out of range")

    if before < 0 or after < 0:
        raise ValueError("window lengths must be non-negative")

    lo = max(0, event_index-before)
    hi = min(len(observations), event_index+after+1)

    return {
        "start_index": lo,
        "end_index": hi-1,
        "observations": observations[lo:hi]
    }


def abnormal_returns(asset_returns, benchmark_returns):
    if len(asset_returns) != len(benchmark_returns) or not asset_returns:
        raise ValueError("matching non-empty return series required")

    return [
        _finite_number(a, "asset_return") - _finite_number(b, "benchmark_return")
        for a, b in zip(asset_returns, benchmark_returns)
    ]


def cumulative_abnormal_return(asset_returns, benchmark_returns):
    return sum(abnormal_returns(asset_returns, benchmark_returns))


def event_study(
    asset_returns, benchmark_returns,
    event_indices, before=1, after=1
):
    ar = abnormal_returns(asset_returns, benchmark_returns)
    results = []

    for idx in event_indices:
        window = event_window(ar, idx, before, after)
        values = window["observations"]

        results.append({
            "event_index": idx,
            "start_index": window["start_index"],
            "end_index": window["end_index"],
            "abnormal_returns": values,
            "car": sum(values)
        })

    return results


def overlapping_events(events, tolerance_seconds=0):
    tolerance = _finite_number(tolerance_seconds, "tolerance_seconds")
    if tolerance < 0:
        raise ValueError("tolerance_seconds cannot be negative")
    parsed = [(event, _event_datetime(event["timestamp"])) for event in events]
    awareness = {stamp.tzinfo is not None for _, stamp in parsed}
    if len(awareness) > 1:
        raise ValueError("all event timestamps must consistently include or omit timezone")
    ordered = [event for event, _ in sorted(parsed, key=lambda item: item[1])]
    result = []
    for i, current in enumerate(ordered):
        for other in ordered[i + 1:]:
            if current.get("subject_key", "MARKET") != other.get("subject_key", "MARKET"):
                continue
            left, right = _comparable_event_times(current["timestamp"], other["timestamp"])
            delta = abs((right - left).total_seconds())
            if delta <= tolerance:
                result.append({
                    "event_a": current["event_id"],
                    "event_b": other["event_id"],
                    "overlap": True,
                    "difference_seconds": delta,
                    "tolerance_seconds": tolerance,
                })
    return result


def source_reliability(event):
    quality = str(event.get("source_quality", "unknown")).lower()

    scores = {
        "official": 1.0,
        "primary": 1.0,
        "verified": .9,
        "reputable": .75,
        "secondary": .6,
        "unknown": None
    }

    return {
        "quality": quality,
        "score": scores.get(quality)
    }


def event_reaction(event_price, prior_price):
    p0 = _finite_number(prior_price, "prior_price")
    p1 = _finite_number(event_price, "event_price")

    if p0 <= 0 or p1 <= 0:
        raise ValueError("prior price must be positive")

    return {
        "absolute_change": p1-p0,
        "return": p1/p0-1
    }


def event_calendar(events):
    normalized = [normalize_event(e) for e in events]
    return sorted(normalized, key=lambda e: _event_datetime(e["timestamp"]))


def event_effect_summary(study_results):
    values = [_finite_number(x["car"], "car") for x in study_results]

    if not values:
        return {
            "count": 0,
            "mean_car": None,
            "positive_ratio": None
        }

    return {
        "count": len(values),
        "mean_car": sum(values)/len(values),
        "positive_ratio": sum(v > 0 for v in values)/len(values)
    }
