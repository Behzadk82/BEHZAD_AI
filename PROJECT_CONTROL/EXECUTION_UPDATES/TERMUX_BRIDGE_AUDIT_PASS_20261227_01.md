# Termux bridge parser acceptance — 2026-12-27

## Evidence
- Bridge startup: READY_V2.
- Installed script SHA-256: `b3fcfd630f9780105e6347d9eb8c1d63e178c5b0a43919cf9f9de037572a7c3e`.
- Repository script SHA-256: same value.
- Audit command ID: `audit-after-bridge-refresh-20261227-02`.
- Candidate file: `PROJECT_CONTROL/RECOVERY_CANDIDATES/MASTER_TASK_LIST_240_CANDIDATE.md`.
- Bytes: 10048.
- SHA-256: `7408e4456f5c0ee2679a4d28695962e495aa5f3820b5591f46411e3e7e91ef9c`.
- Expected hash match: TRUE.
- Numbered items: 240.
- Unique IDs: 240.
- IDs 1–240 complete: TRUE.
- Canonical promotion: NOT_PERFORMED.
- Control file overwrite: NOT_PERFORMED.

## Interpretation
The active Termux bridge now accepts the corrected parser and reports the expected 240 numbered task entries. This validates the parser's section boundary behavior for the selected candidate file. It does not establish canonical provenance; the candidate remains a recovery candidate until independently verified against the authoritative source history.

## Safety
No task list was edited or promoted. The operational SQLite database was not accessed or modified. Arbitrary shell and database access remain disabled in the bridge allowlist.

## Next
Obtain the post-restart status and git_snapshot responses, then reconcile the device HEAD/worktree with main. Build the 240-task-to-capability evidence crosswalk without changing task names, numbers, order, or descriptions.
