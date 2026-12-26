"""Deterministic bounded retry decisions for acquisition responses."""
from __future__ import annotations

import math


TRANSIENT_HTTP_STATUSES = {408, 425, 429, 500, 502, 503, 504}
PERMANENT_HTTP_STATUSES = {400, 401, 403, 404, 405, 410, 422}


def retry_decision(
    *, attempt, max_attempts, http_status=None, network_error=False,
    retry_after_seconds=None, base_delay_seconds=1.0, max_delay_seconds=30.0,
):
    for name, value, minimum in (
        ("attempt", attempt, 1), ("max_attempts", max_attempts, 1),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum or value > 100:
            raise ValueError(f"{name} must be an integer in 1..100")
    if not isinstance(network_error, bool):
        raise ValueError("network_error must be a boolean")
    for name, value in (
        ("base_delay_seconds", base_delay_seconds),
        ("max_delay_seconds", max_delay_seconds),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value < 0:
            raise ValueError(f"{name} must be finite and non-negative")
    if max_delay_seconds < base_delay_seconds:
        raise ValueError("max_delay_seconds must be >= base_delay_seconds")
    if http_status is not None and (
        isinstance(http_status, bool) or not isinstance(http_status, int) or not 100 <= http_status <= 599
    ):
        raise ValueError("http_status must be an integer in 100..599")
    transient = network_error or http_status in TRANSIENT_HTTP_STATUSES
    if http_status in PERMANENT_HTTP_STATUSES:
        transient = False
    if not transient:
        return {"retry": False, "delay_seconds": 0.0, "reason": "permanent_or_success_response"}
    if attempt >= max_attempts:
        return {"retry": False, "delay_seconds": 0.0, "reason": "attempt_limit_reached"}
    if retry_after_seconds is not None:
        if isinstance(retry_after_seconds, bool) or not isinstance(retry_after_seconds, (int, float)) or not math.isfinite(float(retry_after_seconds)) or retry_after_seconds < 0:
            raise ValueError("retry_after_seconds must be finite and non-negative")
        delay = min(float(retry_after_seconds), float(max_delay_seconds))
        source = "retry_after_capped"
    else:
        delay = float(base_delay_seconds)
        for _ in range(min(attempt - 1, 100)):
            delay = min(delay * 2, float(max_delay_seconds))
        source = "bounded_exponential_backoff"
    return {
        "retry": True,
        "delay_seconds": delay,
        "reason": source,
        "attempt": attempt,
        "max_attempts": max_attempts,
    }


__all__ = ["retry_decision", "TRANSIENT_HTTP_STATUSES", "PERMANENT_HTTP_STATUSES"]
