# Coordinated Batch 23 — API security hardening

## Five implementation areas

1. **Sliding-window rate limiting** — process-local request ceilings, bounded client tracking and SHA-256-only caller identity storage.
2. **Request size gate** — configurable maximum Content-Length with explicit 400/413 rejection.
3. **Security response headers** — nosniff, frame denial, no-referrer, permissions policy, same-origin resource policy, no-store and HTTPS-only HSTS.
4. **CORS allowlist** — explicit HTTP(S) origins only, no wildcard and no credentialed cross-origin requests; default is same-origin only.
5. **Security status endpoint** — GET /security/status reports active policy without exposing caller identities or secrets.

## Main files

- src/security/api_security.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_api_security_batch23.py

## Safety

- Rate limiter stores only SHA-256 identity hashes and bounded in-memory windows.
- No raw caller address is logged or returned.
- CORS credentials are disabled; wildcard origins are rejected.
- Sensitive lifecycle promotion/rollback still requires its separate approval token.
- Limits and rate state are process-local; no database persistence.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Live data, Termux/device and deployment: NOT_RUN.
- Canonical 240-task master list: unchanged.
- CI: pending exact Batch 23 PR head.
