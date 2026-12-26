# Coordinated Batch 24 — safe source release and Termux deployment preparation

## Five implementation areas

1. **Termux preflight** — read-only Python/architecture/disk/SQLite-runtime and project-layout checks; imports SQLite runtime but never opens the operational DB.
2. **Source-only release package builder** — allowlisted source/docs/tests/dashboard/config entrypoints, deterministic SHA-256 manifest, explicit exclusion of databases, market data, logs, backups, node_modules and key material.
3. **Package verifier** — rejects path traversal, duplicate entries, forbidden runtime data and manifest/file hash mismatches.
4. **Dry-run-first safe installer and rollback** — preserves local differences by default; only explicitly allowlisted source paths can be replaced; creates code backups; rollback restores only files still matching installed hashes.
5. **Safety report and CLI** — JSON preflight/build/plan/apply/rollback reports with database/master-list safety markers.

## Main files

- tools/release/termux_preflight.py
- tools/release/package_builder.py
- tools/release/safe_installer.py
- .github/workflows/source-package.yml
- tests/test_safe_release_tools_batch24.py

## Installation policy

- Package is source-only; operational SQLite, market data, user files, backups, secrets and environment files are excluded.
- Default install action is dry-run. An explicit apply flag is required for writes.
- Existing local modifications are preserved unless the exact relative source path is explicitly listed for replacement.
- Canonical PROJECT_CONTROL/MASTER_TASK_LIST.md is never installed or replaced by this tool.
- No files are deleted except newly created package files during an explicit rollback, and only if their installed hash is unchanged.
- The operational DB is never opened, copied, migrated, replaced or deleted.

## Acceptance

- GitHub Actions workflow builds and uploads a verified source-only ZIP artifact on the Batch 24 branch or manual dispatch.
- CI pending exact Batch 24 PR head.
- Termux/device execution: NOT_RUN.
- No package installed on the user's device.
- No operational DB access or modification.
- Canonical 240-task master list remains unchanged.
