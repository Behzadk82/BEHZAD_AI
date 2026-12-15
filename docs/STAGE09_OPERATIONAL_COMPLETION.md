# Stage 09 — Operational completion package R3

## Scope and implementation status

This package closes implementation gaps discovered after the first Stage 09 installation. It preserves the existing 0015–0017 migrations and adds migration 0021. It does not modify any applied migration. Migration 0018, if present in an existing installation, is left untouched; the LLM run ledger is created idempotently by 0021.

| ID | Capability | Implemented behavior | Acceptance still required |
|---|---|---|---|
| 96 | News/disclosure sources | HTTPS RSS/Atom and JSON ingestion, raw payload hash, source checks, deduplication | Approved feed/API terms and live source evidence |
| 97 | Social networks | Official JSON API path with fail-closed platform rights checks | Credentials, API tier and rights review; Telegram broad aggregation excluded |
| 98 | Investor surveys | Typed observations; population, sample, questionnaire, field dates, methodology and weighting gates | Named real survey source and verified sample provenance |
| 99 | Fund flows | Typed inflow/outflow with currency, unit and measurement basis; negative/non-finite values rejected | Actual cash-flow feed; unit changes/NAV estimates must not be mislabeled as cash |
| 100 | Trader positioning | Typed positions with methodology, participant definition and coverage | Authoritative/licensed feed and methodology evidence |
| 101 | Publisher/source quality | Explainable weighted score and persisted source rights metadata | Human review of terms, ownership and permitted reuse |
| 102 | News deduplication | Exact content hash and title-token similarity | Measure duplicate rate on a representative live corpus |
| 103 | Financial NER | Persian/English rule-based ticker, currency, metric, event, organization and person extraction | Validate/extend aliases against labeled issuer/news corpus; baseline is not a trained model |
| 104 | Earnings calls | Rights gate, transcript version/hash and prepared remarks vs Q&A analysis | Licensed/authorized transcript corpus; no raw transcript retained in typed payload |
| 105 | Financial NLP/LLM | Explicit provider adapter callable and persisted provider/model/task/input/output hashes | Configure a real provider, assess data-processing terms and evaluate on labeled corpus |
| 106 | Confidence calibration/coverage | Brier score, ECE, bin-level reliability and source freshness/coverage diagnostics | Independently labeled observations and time-separated validation |

## Persistence and safety

- All records use the central SQLite `Database` gateway.
- Migration 0021 adds legal/access metadata columns and `market_sentiment_llm_execution_runs` (independent of the legacy 0018 table).
- Typed observations first write a quality assessment; only accepted observations are persisted.
- The LLM adapter is explicit/injected. No hidden provider, credential, synthetic response, or automatic remote call is assumed.
- LLM input/output bodies are not stored by the run ledger; hashes and run metadata are stored for auditability.
- The installer creates a database backup before migration, backs up overwritten files, runs focused tests and database health check, and restores files/database if installation fails.

## R4 hardening

- Runtime checks fail closed if the source lacks a recorded HTTPS terms URL, documented access basis, review timestamp or retention policy.
- A caller boolean alone cannot authorize network collection. Social sources require the same recorded rights metadata plus platform-specific rights conditions.
- Coverage reports expose rights-review readiness separately from technical reachability.
- Baseline migration-count tests now derive the expected count from the installed schema catalog rather than assuming the project permanently stops at migration 0014.

## Acceptance rule

`PACKAGE_09_INSTALL: PASS` proves installation and automated tests only. The stage remains `IN_PROGRESS` / `AWAITING_SOURCE` until actual authorized sources are connected, representative real observations are ingested, provenance/freshness/coverage/quality are measured, and labeled data supports calibration evaluation. No synthetic data may be used to pass these gates.
