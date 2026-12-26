"""API security primitives: bounded rate limiting, CORS allowlists and safe headers."""
from __future__ import annotations

import hashlib
import math
import time
from collections import deque, OrderedDict
from threading import RLock
from urllib.parse import urlsplit


def parse_cors_origins(value):
    if value is None or not str(value).strip():
        return []
    origins = []
    for item in str(value).split(","):
        origin = item.strip()
        parsed = urlsplit(origin)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.path not in {"", "/"}
            or parsed.query or parsed.fragment
            or parsed.username or parsed.password
            or "*" in origin
        ):
            raise ValueError("CORS origins must be explicit http(s) origins without paths or wildcards")
        normalized = f"{parsed.scheme}://{parsed.netloc}"
        if normalized not in origins:
            origins.append(normalized)
    return origins


class InMemoryRateLimiter:
    """Process-local sliding window keyed by a one-way hash of caller identity."""

    def __init__(self, *, max_requests=120, window_seconds=60.0, max_clients=2048):
        if isinstance(max_requests, bool) or not isinstance(max_requests, int) or max_requests < 1:
            raise ValueError("max_requests must be positive")
        if isinstance(window_seconds, bool) or not isinstance(window_seconds, (int, float)) or not math.isfinite(float(window_seconds)) or window_seconds <= 0:
            raise ValueError("window_seconds must be finite and positive")
        if isinstance(max_clients, bool) or not isinstance(max_clients, int) or max_clients < 1:
            raise ValueError("max_clients must be positive")
        self.max_requests = max_requests
        self.window_seconds = float(window_seconds)
        self.max_clients = max_clients
        self._clients = OrderedDict()
        self._lock = RLock()

    def allow(self, identity, *, now=None):
        if not isinstance(identity, str) or not identity:
            identity = "unknown"
        current = time.monotonic() if now is None else float(now)
        if not math.isfinite(current):
            raise ValueError("rate limiter clock must be finite")
        key = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        with self._lock:
            history = self._clients.get(key)
            if history is None:
                if len(self._clients) >= self.max_clients:
                    self._clients.popitem(last=False)
                history = deque()
                self._clients[key] = history
            else:
                self._clients.move_to_end(key)
            cutoff = current - self.window_seconds
            while history and history[0] <= cutoff:
                history.popleft()
            if len(history) >= self.max_requests:
                retry_after = max(0.0, self.window_seconds - (current - history[0]))
                return {
                    "allowed": False,
                    "remaining": 0,
                    "retry_after_seconds": retry_after,
                    "identity_stored": "hashed_only",
                }
            history.append(current)
            return {
                "allowed": True,
                "remaining": self.max_requests - len(history),
                "retry_after_seconds": 0.0,
                "identity_stored": "hashed_only",
            }

    def snapshot(self):
        with self._lock:
            return {
                "max_requests": self.max_requests,
                "window_seconds": self.window_seconds,
                "tracked_clients": len(self._clients),
                "max_clients": self.max_clients,
                "identity_storage": "sha256_hash_only",
                "durability": "process_local_not_persisted",
            }


def request_content_length_gate(content_length, *, max_bytes=2_000_000):
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("max_bytes must be positive")
    if content_length is None:
        return {"allowed": True, "content_length": None, "max_bytes": max_bytes}
    try:
        size = int(content_length)
    except (TypeError, ValueError) as exc:
        raise ValueError("Content-Length must be an integer") from exc
    if size < 0:
        raise ValueError("Content-Length must be non-negative")
    return {
        "allowed": size <= max_bytes,
        "content_length": size,
        "max_bytes": max_bytes,
    }


def security_headers(*, request_is_https=False):
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cross-Origin-Resource-Policy": "same-origin",
        "X-Permitted-Cross-Domain-Policies": "none",
        "Cache-Control": "no-store",
    }
    if request_is_https:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return headers


def build_security_status(*, max_requests, window_seconds, max_body_bytes, cors_origins):
    return {
        "status": "CONFIGURED",
        "rate_limit": {
            "max_requests": max_requests,
            "window_seconds": window_seconds,
            "identity_storage": "hashed_only",
        },
        "max_request_body_bytes": max_body_bytes,
        "cors": {
            "mode": "explicit_allowlist" if cors_origins else "same_origin_only",
            "allowed_origins": list(cors_origins),
            "credentials": False,
            "wildcard_allowed": False,
        },
        "security_headers": sorted(security_headers().keys()),
        "sensitive_lifecycle_routes": "approval_token_required",
        "durability": "process_local_not_persisted",
    }


__all__ = [
    "parse_cors_origins", "InMemoryRateLimiter",
    "request_content_length_gate", "security_headers",
    "build_security_status",
]
