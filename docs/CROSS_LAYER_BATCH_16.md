# Coordinated Batch 16 — acquisition control and reconciliation

## Five implementation areas

1. **Versioned checkpoints** — process-local checkpoint ledger with compare-and-swap versions, monotonic sequence/time, payload digest and idempotent same-sequence behavior. Rewind requires a separate future-approved workflow; it is not exposed here.
2. **Bounded retry policy** — classify transient/permanent HTTP failures, enforce attempt ceilings, deterministic exponential backoff and capped Retry-After. No retry is executed automatically.
3. **Deterministic scheduling** — calculate due sources from last-attempt timestamps and source minimum intervals, cap due-source count, and report deferred sources. No timers or provider requests.
4. **Ingestion reconciliation** — verify capture = staged + quarantined and staged = persisted + duplicates + failed + not-attempted; discrepancies are explicit.
5. **Control API/dashboard** — POST /data/acquisition-control-plan combines schedule, retry decisions and reconciliation into a read-only Persian RTL planning panel.

## Main files

- src/data/checkpoints.py
- src/data/retry_policy.py
- src/data/scheduling.py
- src/data/reconciliation.py
- src/data/acquisition_control.py
- src/ai_ecosystem/serving/project_app.py
- tests/test_acquisition_control_batch16.py
- frontend/src/AcquisitionControlPanel.tsx
- frontend/src/acquisition-control.css
- frontend/src/main.tsx

## Safety

- Checkpoints are process-local and NOT durable; no database persistence or schema migration.
- Scheduling and retry outputs are plans only; no timers, sleeps, network calls or automatic retries.
- Operational SQLite: NOT_OPENED and NOT_MODIFIED.
- Live providers: NOT_RUN.
- Termux/device and deployment: NOT_RUN.
- Real order execution: NOT_SUPPORTED.
- Canonical 240-task master list: unchanged.
- CI: pending exact Batch 16 PR head.
