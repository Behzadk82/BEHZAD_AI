"""Thread-safe process-local counters gauges and bounded histograms."""
from __future__ import annotations

import math
import re
from threading import RLock

_EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
_IPV4 = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")


_NAME = re.compile(r"^[a-zA-Z_:][a-zA-Z0-9_:]{0,127}$")


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be finite numeric")
    return float(value)


def _labels(labels):
    if labels is None:
        return ()
    if not isinstance(labels, dict) or len(labels) > 8:
        raise ValueError("labels must be a mapping with at most 8 keys")
    normalized = []
    for key, value in sorted(labels.items()):
        if not isinstance(key, str) or not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]{0,31}$", key):
            raise ValueError("metric label names must be low-cardinality identifiers")
        if not isinstance(value, (str, int, bool)):
            raise ValueError("metric label values must be short scalar values")
        text = str(value)
        if (
            len(text) > 64 or _EMAIL.search(text) or _IPV4.match(text)
            or any(term in key.lower() for term in ("token", "secret", "password", "user", "email", "ip"))
        ):
            raise ValueError("sensitive or high-cardinality metric labels are not allowed")
        normalized.append((key, text))
    return tuple(normalized)


class InMemoryMetricsRegistry:
    def __init__(self, *, max_series=5000):
        if isinstance(max_series, bool) or not isinstance(max_series, int) or max_series < 1:
            raise ValueError("max_series must be positive")
        self.max_series = max_series
        self._counters = {}
        self._gauges = {}
        self._histograms = {}
        self._lock = RLock()

    @staticmethod
    def _key(name, labels):
        if not isinstance(name, str) or not _NAME.match(name):
            raise ValueError("metric name is invalid")
        return (name, _labels(labels))

    def increment(self, name, amount=1, *, labels=None):
        value = _number(amount, "counter increment")
        if value < 0:
            raise ValueError("counter increment must be non-negative")
        key = self._key(name, labels)
        with self._lock:
            if key not in self._counters and self._series_count() >= self.max_series:
                raise ValueError("metric series limit reached")
            updated = self._counters.get(key, 0.0) + value
            if not math.isfinite(updated):
                raise ValueError("counter total overflowed")
            self._counters[key] = updated
            return updated

    def set_gauge(self, name, value, *, labels=None):
        number = _number(value, "gauge value")
        key = self._key(name, labels)
        with self._lock:
            if key not in self._gauges and self._series_count() >= self.max_series:
                raise ValueError("metric series limit reached")
            self._gauges[key] = number
            return number

    def observe(self, name, value, *, labels=None):
        number = _number(value, "histogram observation")
        if number < 0:
            raise ValueError("histogram observation must be non-negative")
        key = self._key(name, labels)
        with self._lock:
            if key not in self._histograms and self._series_count() >= self.max_series:
                raise ValueError("metric series limit reached")
            state = self._histograms.setdefault(key, {"count": 0, "sum": 0.0, "min": None, "max": None})
            state["count"] += 1
            updated_sum = state["sum"] + number
            if not math.isfinite(updated_sum):
                raise ValueError("histogram sum overflowed")
            state["sum"] = updated_sum
            state["min"] = number if state["min"] is None else min(state["min"], number)
            state["max"] = number if state["max"] is None else max(state["max"], number)
            return dict(state)

    def _series_count(self):
        return len(set(self._counters) | set(self._gauges) | set(self._histograms))

    def snapshot(self):
        with self._lock:
            def rows(source):
                return [
                    {"name": key[0], "labels": dict(key[1]), "value": value}
                    for key, value in sorted(source.items(), key=lambda item: item[0])
                ]
            return {
                "counters": rows(self._counters),
                "gauges": rows(self._gauges),
                "histograms": rows(self._histograms),
                "series_count": self._series_count(),
                "max_series": self.max_series,
                "durability": "process_local_not_persisted",
            }


__all__ = ["InMemoryMetricsRegistry"]
