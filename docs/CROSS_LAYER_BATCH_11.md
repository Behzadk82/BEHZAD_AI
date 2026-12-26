# Cross-layer implementation batch 11

## Objective
Connect the existing market indicator, point-in-time fundamental, event-study and AI evaluation components through the existing central core orchestration path. This batch adds a deterministic research snapshot and a stable read-only API response envelope; it does not create a second database, API server, orchestrator or dashboard application.

## Five coordinated work areas
1. Canonical input gate — src/core/research_contracts.py enforces stable instrument identity, timezone-aware timestamps, chronological market bars and the requested as-of cutoff.
2. Unified analysis orchestration — src/core/research_orchestration.py calculates the canonical indicator snapshot, point-in-time fundamental features, optional event study and optional OOS model/explainability sections, then assembles the existing integrated report.
3. Lineage manifest — each snapshot carries market source IDs/hash, fundamental source/document IDs, event count and model dataset hash when supplied; the manifest is SHA-256 identified.
4. Read-only API contract — src/reporting/api_contract.py wraps snapshots in schema version 1.0, requires research-only scope and explicitly forbids order execution.
5. API and Persian RTL dashboard integration — POST /research/snapshot in src/ai_ecosystem/serving/project_app.py calls the in-memory orchestrator and returns the versioned read-only envelope. frontend/src/ResearchSnapshotPanel.tsx submits source-provided JSON and renders coverage, section status, provenance limitations and no-order-execution metadata.

## Dashboard consumption contract

The integrated dashboard mounts ResearchSnapshotPanel.tsx from frontend/src/main.tsx. It sends a caller-supplied JSON research payload to POST /research/snapshot. The endpoint does not persist the payload; it computes and returns a report in memory.
The dashboard must read only response.data and response.meta. Display status, research_input_gate, coverage, verification_status, limitations, and each report section status. Render missing, rejected, stale or identity-mismatched components as unavailable; never replace them with zero or inferred values. Keep all timestamps with timezone labels and show source lineage. The UI is a read-only consumer; it must not write to SQLite or expose order-submission actions.

## Acceptance boundaries
- Unit fixtures only; no external market/Codal source was accessed.
- No operational SQLite path was resolved, opened, migrated or modified.
- No migration was added or applied.
- No brokerage/exchange connectivity or real order execution was introduced.
- Source authorization, real-data semantic review and Termux/device acceptance remain pending. The API route and dashboard panel are implemented but await CI and runtime acceptance.
- The canonical 240-task master list is not modified or renumbered.
