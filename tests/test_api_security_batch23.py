import pytest

from src.security.api_security import (
    InMemoryRateLimiter,
    build_security_status,
    parse_cors_origins,
    request_content_length_gate,
    security_headers,
)


def test_sliding_window_rate_limiter_blocks_and_recovers_without_raw_identity_storage():
    limiter = InMemoryRateLimiter(max_requests=2, window_seconds=10, max_clients=2)
    assert limiter.allow("192.0.2.10", now=0)["allowed"] is True
    assert limiter.allow("192.0.2.10", now=1)["allowed"] is True
    blocked = limiter.allow("192.0.2.10", now=2)
    assert blocked["allowed"] is False
    assert blocked["retry_after_seconds"] == pytest.approx(8)
    recovered = limiter.allow("192.0.2.10", now=10.1)
    assert recovered["allowed"] is True
    status = limiter.snapshot()
    assert status["identity_storage"] == "sha256_hash_only"
    assert "192.0.2.10" not in str(status)


def test_rate_limiter_bounds_tracked_clients_and_validates_clock():
    limiter = InMemoryRateLimiter(max_requests=3, window_seconds=5, max_clients=1)
    limiter.allow("client-a", now=1)
    limiter.allow("client-b", now=2)
    assert limiter.snapshot()["tracked_clients"] == 1
    with pytest.raises(ValueError, match="finite"):
        limiter.allow("client-c", now=float("nan"))


def test_cors_parser_requires_explicit_safe_origins():
    assert parse_cors_origins("https://example.com, http://localhost:3000,https://example.com/") == [
        "https://example.com", "http://localhost:3000"
    ]
    assert parse_cors_origins(None) == []
    with pytest.raises(ValueError, match="explicit"):
        parse_cors_origins("*")
    with pytest.raises(ValueError, match="explicit"):
        parse_cors_origins("https://example.com/path")
    with pytest.raises(ValueError, match="explicit"):
        parse_cors_origins("ftp://example.com")


def test_content_length_gate_and_security_headers_are_explicit():
    assert request_content_length_gate("1024", max_bytes=2048)["allowed"] is True
    assert request_content_length_gate("4096", max_bytes=2048)["allowed"] is False
    assert request_content_length_gate(None)["allowed"] is True
    with pytest.raises(ValueError, match="integer"):
        request_content_length_gate("unknown")
    headers = security_headers(request_is_https=True)
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Cache-Control"] == "no-store"
    assert "Strict-Transport-Security" in headers


def test_security_status_reports_same_origin_default_and_no_credentials():
    status = build_security_status(
        max_requests=120, window_seconds=60,
        max_body_bytes=2_000_000, cors_origins=[],
    )
    assert status["cors"]["mode"] == "same_origin_only"
    assert status["cors"]["credentials"] is False
    assert status["cors"]["wildcard_allowed"] is False
    assert status["rate_limit"]["identity_storage"] == "hashed_only"
