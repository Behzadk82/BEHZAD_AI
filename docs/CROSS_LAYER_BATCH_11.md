# Cross-layer implementation batch 11

## Objective
Connect the existing market indicator, point-in-time fundamental, event-study and AI evaluation components through the existing central core orchestration path. This batch adds a deterministic research snapshot and a stable read-only API response envelope; it does not create a second database, API server, orchestrator or dashboard application.

## Five coordinated work areas
1. Canonical input gate — src/core/research_contracts.py enforces stable instrument identity, timezone-aware timestamps, chronological market bars and the requested as-of cutoff.
2. Unified analysis orchestration — src/core/research_orchestration.py calculates the canonical indicator snapshot, point-in-time fundamental features, optional event study and optional OOS model/explainability sections, then assembles the existing integrated report.
3. Lineage manifest — each snapshot carries market source IDs/hash, fundamental source/document IDs, event count and model dataset hash when supplied; the manifest is SHA-256 identified.
4. Read-only API contract — src/reporting/api_contract.py wraps snapshots in schema version 1.0, requires research-only scope and explicitly forbids order execution.
5. Dashboard-consumer contract and regression coverage — this document defines the stable JSON envelope for a Persian RTL dashboard to consume without direct database access; tests cover identity, chronology, point-in-time joins, partial data and response safety.

## Dashboard consumption contract
The dashboard must read only response.data and response.meta. Display status, research_input_gate, coverage, verification_status, limitations, and each report section status. Render missing, rejected, stale or identity-mismatched components as unavailable; never replace them with zero or inferred values. Keep all timestamps with timezone labels and show source lineage. The UI is a read-only consumer; it must not write to SQLite or expose order-submission actions.

## Acceptance boundaries
- Unit fixtures only; no external market/Codal source was accessed.
- No operational SQLite path was resolved, opened, migrated or modified.
- No migration was added or applied.
- No brokerage/exchange connectivity or real order execution was introduced.
- Source authorization, real-data semantic review, API route wiring and Termux/device acceptance remain pending.
- The canonical 240-task master list is not modified or renumbered.
