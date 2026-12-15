# Stage 09 — typed observation quality gates

This increment adds strict, explainable readiness checks for survey, fund-flow, trader-positioning and earnings-call observations, plus a source coverage snapshot. Missing methodology is reported as `AWAITING_METHODOLOGY`; invalid values or unconfirmed transcript reuse rights are rejected. No values are inferred or fabricated.

A source marked `TECHNICALLY_REACHABLE` only passed a recent recorded connectivity check. It is not proof of data completeness, legal reuse rights, statistical representativeness, or accuracy. `READY_FOR_SOURCE_VALIDATION` means the payload contract is complete; it does not mean the source itself has passed acceptance.

Use `assess_observation(kind, payload)` before persisting typed observations. Use `source_coverage_snapshot(db)` for current registration/check freshness and item/observation counts.
