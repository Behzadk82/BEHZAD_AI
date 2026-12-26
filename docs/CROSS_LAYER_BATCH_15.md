# Coordinated Batch 15 — source governance and acquisition readiness

## Five implementation areas

1. **Conservative source catalog** — declarative provider identity, official/unofficial status, supported data domains, HTTPS base hosts, declared timezone, freshness SLA and request/byte/record budgets. TSETMC CDN and Codal search remain unofficial and awaiting review by default.
2. **Fail-closed source permission policy** — requires a supported data domain, approved catalog state, authorization evidence reference, reviewed terms, explicit operator approval and acknowledgement for unofficial sources. Endpoints must match an allowlisted HTTPS host.
3. **Source health and freshness** — compute success rate, p50 latency, last successful observation and freshness from supplied observations only. No live requests are made.
4. **Acquisition budgets** — enforce cycle-wide and per-source request counts, retry counts, byte totals and record totals without hidden retry or sleep behavior.
5. **Readiness API and Persian RTL panel** — GET /data/source-catalog and POST /data/source-readiness return policy, health and budget gates. Acquisition is READY only when all gates pass; failed/stale/degraded health or exhausted budgets block acquisition.

## Main files

- src/data/source_catalog.py
- src/data/source_policy.py
- src/data/source_health.py
- src/data/acquisition_budget.py
- src/data/source_readiness.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_source_governance_batch15.py
- frontend/src/SourceReadinessPanel.tsx
- frontend/src/source-readiness.css
- frontend/src/main.tsx

## Safety

- Default source permissions remain AWAITING_REVIEW.
- No provider network calls are made by catalog, policy, health or readiness calculations.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Migration: NOT_APPLIED.
- Termux/device and deployment: NOT_RUN.
- Real order execution: NOT_SUPPORTED.
- Canonical 240-task master list: unchanged.
- CI: pending exact Batch 15 PR head.
