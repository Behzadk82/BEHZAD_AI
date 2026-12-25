# Coordinated Batch 12 — research model lifecycle and monitoring

## Five implementation areas

1. **Research model lifecycle and release gates** — compare candidate and baseline runs on the same dataset hash/task; require chronological holdout, leakage guard, purge gap at least the declared target horizon, minimum OOS sample count, finite metric, source authorization and verified artifact SHA-256. Promotion/rollback require explicit approval. Rollback resolves the latest champion even when later assessment events exist.
2. **Walk-forward fold aggregation** — summarize each metric using mean, population dispersion, minimum, maximum and per-fold values. Aggregation never makes a promotion decision.
3. **Probability calibration and threshold diagnostics** — Brier score, equal-width reliability bins, expected calibration error, and operator-supplied classification thresholds. No automatic threshold optimization.
4. **Feature drift monitoring** — per-feature PSI and standardized mean shift, identical feature-set validation, timezone-aware observation times, and persistence through the existing central artifact service.
5. **API/dashboard integration** — lifecycle status, candidate assessment, approval-token-gated promotion/rollback, feature monitoring, and lifecycle/release-gate fields in the existing dashboard adapter.

## Main files

- src/ai_ecosystem/model_lifecycle.py
- src/ai_ecosystem/workflows.py
- src/ai_ecosystem/calibration.py
- src/ai_ecosystem/model_monitoring.py
- src/ai_ecosystem/project_dashboard.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_stage08_model_lifecycle.py
- tests/test_stage08_calibration_monitoring_batch12.py

## API

- GET /models/{model_name}/lifecycle
- POST /models/{model_name}/assess
- POST /models/{model_name}/promote
- POST /models/{model_name}/rollback
- POST /models/{model_name}/feature-monitor

Promotion and rollback require both explicit approval and configured BEHZAD_AI_LIFECYCLE_ADMIN_TOKEN, sent in X-Lifecycle-Approval-Token. If the environment secret is absent, these operations remain disabled.

## Acceptance and safety

- Tests added; final CI must be checked against the exact branch head.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED in this implementation session.
- Migration: NOT_APPLIED.
- Real market data, real source authorization, and production model evaluation: NOT_RUN.
- Termux/device and dashboard deployment: NOT_RUN.
- Real order execution: NOT_SUPPORTED.
- Canonical PROJECT_CONTROL/MASTER_TASK_LIST.md: unchanged; no canonical task number has been assigned or changed.
