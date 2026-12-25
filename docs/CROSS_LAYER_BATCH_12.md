# Cross-layer implementation batch 12 — model lifecycle and release governance

## Five coordinated work areas

1. **Comparable out-of-sample release gate** — `src/ai_ecosystem/model_lifecycle.py` validates chronological holdout status, leakage guards, purge gap, minimum test observations, same dataset fingerprint and task, finite metric comparison against a baseline, explicit source-authorization assertion and candidate artifact SHA-256.
2. **Append-only lifecycle state** — `PersistentModelLifecycle` stores assessment, promotion and rollback events through the existing `QuantAISentimentService` artifact store. No new database or schema migration is introduced.
3. **Integrity-checked artifact promotion** — the candidate artifact must be inside `models/stage08`, exist locally and match its SHA-256 before promotion. Artifacts are not deserialized by the lifecycle gate.
4. **Controlled promotion and rollback API** — `GET /models/{model_name}/lifecycle`, `POST /models/{model_name}/assess`, `POST /models/{model_name}/promote`, and `POST /models/{model_name}/rollback` are added to the existing persistent project API.
5. **Dashboard lifecycle visibility and regression tests** — the read-only dashboard adapter exposes champion status and the latest release gate. Tests use temporary fixture artifacts and an in-memory service stub; no operational database is used.

## Release policy

- Candidate and baseline must be evaluated on the same dataset hash and task.
- Both runs must carry chronological holdout leakage guards.
- Candidate test sample count must meet the configured minimum (default 20).
- Candidate purge gap must be valid and at least the declared target horizon when that metadata exists.
- Default comparison metric is RMSE; candidate degradation must not exceed the configured tolerance (default 0%).
- Source authorization/semantics must be explicitly asserted. This is an operator assertion, not an automated legal or data-quality determination.
- Candidate artifact path must remain under `models/stage08` and SHA-256 must match.
- Promotion and rollback require both the explicit approval field and a configured `BEHZAD_AI_LIFECYCLE_ADMIN_TOKEN` sent in `X-Lifecycle-Approval-Token`. If the environment secret is absent, these operations remain disabled.
- This is research-model selection only. It never authorizes or submits real orders.

## Files

- `src/ai_ecosystem/model_lifecycle.py`
- `src/ai_ecosystem/serving/project_app.py`
- `src/ai_ecosystem/project_dashboard.py`
- `tests/test_stage08_model_lifecycle.py`

## Acceptance and safety

- CI is triggered by the branch commits; final result must be checked against the latest branch SHA.
- Tests use temporary artifacts and fake in-memory service data.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED by this implementation.
- No migration created or applied.
- No real market data, external source, model training, or artifact promotion was performed.
- Termux/device acceptance: NOT_RUN.
- Canonical 240-task master list: NOT_MODIFIED.
- No real order execution or brokerage/exchange integration.
