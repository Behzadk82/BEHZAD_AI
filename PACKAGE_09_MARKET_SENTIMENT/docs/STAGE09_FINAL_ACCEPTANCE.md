# Stage 09 — final acceptance and operational handover

## Scope

This package covers capability IDs 96–106 as defined by the BEHZAD_AI master roadmap. It consolidates the existing Stage 09 implementation; it does not add scope outside the master list.

## Verified in the supplied source archive

- Central SQLite integrity check: `ok`.
- Existing source registration: PoolNews Bourse RSS, source ID `7a5e49e8-859f-4114-bd1a-f336cab9f56a`.
- Stage 09 source checks in the archived database: 0.
- Stage 09 news items and observations in the archived database: 0.
- PoolNews rights metadata: not recorded (`terms_url`, `access_basis`, `retention_policy`, `last_rights_reviewed_at` are NULL).
- The archived Stage 09 package test had a test-root path defect. The test now resolves the project root correctly.

## Acceptance gates that cannot be self-certified

A public RSS URL or a successful HTTP response does not establish permission to retain or process publisher content. The operator must review the publisher's current terms and record the actual terms URL, the specific permitted access/use basis, retention policy and review timestamp. Only then may the runtime `check` command be executed with `--confirm-terms-reviewed`.

No publisher permission is fabricated by this package. If permission is unclear or unavailable, keep the source disabled/blocked and record `AWAITING_SOURCE`.

Capabilities 97–100 and 104 also require their own authorized providers and documented methodology. A generic news RSS feed cannot substitute for social APIs, representative investor surveys, actual fund cash-flow records, authoritative trader positioning, or earnings-call transcripts.

## Termux acceptance sequence

1. Install the package using `INSTALL_PACKAGE_09.py` from the extracted project root.
2. Run `python scripts/stage09_source_admin.py coverage` and `summary`.
3. For each publisher whose terms have been reviewed by the operator, record rights using the `rights` command. Do not copy generic legal text or infer permission.
4. Run a bounded source check only after rights metadata is recorded.
5. Verify non-zero records inserted, publication timestamps, canonical URLs/external IDs, response hashes, duplicate rate, missingness and source coverage.
6. Evaluate NLP/NER and confidence calibration only against independently labelled, time-separated real observations.
7. Record each unavailable capability as `AWAITING_SOURCE`; do not manufacture data to close a gate.

Example commands (replace placeholders only with facts verified by the operator):

```bash
python scripts/stage09_source_admin.py coverage
python scripts/stage09_source_admin.py summary
python scripts/stage09_source_admin.py rights --source-id 'SOURCE_ID' \
  --terms-url 'VERIFIED_TERMS_URL' \
  --access-basis 'SPECIFIC_PERMITTED_USE_CONFIRMED_BY_OPERATOR' \
  --retention-policy 'VERIFIED_RETENTION_POLICY'
python scripts/stage09_source_admin.py check --source-id 'SOURCE_ID' --confirm-terms-reviewed
```

## Status rule

`PACKAGE_09_INSTALL: PASS` means installation and automated tests passed. It does not mean Stage 09 is complete. Stage 09 may become `Completed` only after all applicable real-source gates are evidenced in the Termux database and the final operational acceptance report is generated. Current status remains `IN_PROGRESS` / `AWAITING_SOURCE`.
