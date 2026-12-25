# Coordinated Batch 22 — observability, readiness and alerts

## Five implementation areas

1. **Structured operational events** — event envelope with trace ID, timestamp, severity, duration, SHA-256 content hash and recursive redaction of secret fields and common token strings.
2. **Metrics registry** — thread-safe process-local counters, gauges and histograms; finite numeric checks, series cap and sensitive/high-cardinality label rejection.
3. **Component readiness** — required component aggregation with READY/DEGRADED/NOT_READY, missing and unavailable dependency reporting, timezone-aware observation and redacted details.
4. **Alert evaluation** — declarative gt/gte/lt/lte/eq rules with OK/FIRING/NO_DATA states; no outbound notifications.
5. **Preview API/dashboard** — POST /observability/preview, POST /observability/metrics/record and GET /observability/metrics; Persian RTL panel.

## Main files

- src/observability/events.py
- src/observability/metrics.py
- src/observability/health.py
- src/observability/alerts.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_observability_batch22.py
- frontend/src/ObservabilityPanel.tsx
- frontend/src/observability-panel.css
- frontend/src/main.tsx

## Safety

- Metrics and events are process-local; no durable persistence.
- Secret fields and common token strings are redacted before event return.
- Metric label keys/values are constrained to reduce sensitive/high-cardinality data.
- Readiness uses caller-supplied component statuses; no live dependency probes are executed.
- Alerts are evaluated only; no email, webhook, SMS or external notification is sent.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Live data, Termux/device and deployment: NOT_RUN.
- Canonical 240-task master list: unchanged.
- CI: pending exact Batch 22 PR head.
