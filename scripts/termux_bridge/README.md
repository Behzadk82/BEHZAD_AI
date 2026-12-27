# BEHZAD_AI Termux Bridge v2

The bridge receives a fixed allowlist of commands from GitHub Issue #39. It is not a general remote shell.

## Runtime

Run the bridge from Termux with the project repository available locally:

```bash
PROJECT="/storage/emulated/0/Download/BEHZAD_AI"
mkdir -p "$HOME/behzad_bridge"
python "$HOME/behzad_bridge/behzad_bridge.py" --project "$PROJECT"
```

Keep the process running while remote commands are required. The bridge uses `gh auth token` to poll and post Issue #39 comments. Git repository transport remains configured separately and should use the repository's SSH remote.

## Allowed commands

Post one exact command per Issue #39 comment, with a unique request ID:

- `BEHZAD_BRIDGE {"id":"status-001","op":"status"}`
- `BEHZAD_BRIDGE {"id":"snapshot-001","op":"git_snapshot"}`
- `BEHZAD_BRIDGE {"id":"python-001","op":"python_env"}`
- `BEHZAD_BRIDGE {"id":"audit-001","op":"audit_task_list"}`
- `BEHZAD_BRIDGE {"id":"sync-001","op":"sync_main"}`
- `BEHZAD_BRIDGE {"id":"stage01-001","op":"stage01_diagnostic"}`
- `BEHZAD_BRIDGE {"id":"stage01-db-001","op":"stage01_db_readonly_audit"}`

The bridge posts `BEHZAD_BRIDGE_RESULT <id>` with the result.

## Stage01 diagnostic boundary

`stage01_diagnostic` accepts no user-supplied arguments. It runs only the fixed script `scripts/termux_bridge/stage01_readonly_diagnostic.py`.

- HTTP GET only, fixed TSETMC and Codal hosts, 20-second timeout, 1 MiB response cap.
- Redirects are accepted only when the destination host remains on the allowlist.
- Reports response metadata, hashes and JSON shape; raw response bodies are not saved.
- Reports are written under `$HOME/behzad_bridge/reports`, outside the project tree.
- The network diagnostic does not open SQLite.
- `stage01_db_readonly_audit` is a separate fixed operation: it opens only `/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3` with SQLite URI `mode=ro`, sets `query_only`, and reads integrity, foreign-key, schema, and allowlisted table counts only.
- It stops before opening if any SQLite WAL, SHM, or rollback-journal sidecar exists. It never reads raw payload contents, applies migrations, or writes to the database.
- Its report is written under `$HOME/behzad_bridge/reports`, outside the project tree.
- RSS/Atom remains pending until permitted feed URLs are evidenced in the source registry; the diagnostic does not invent or enable feeds.

A successful HTTP probe is connectivity/schema evidence only. It does not establish ingestion completeness, instrument identity correctness, data quality, or Stage01 acceptance.

## Security boundary

- Only commands authored by the repository owner are considered.
- Arbitrary shell, arbitrary URLs, database writes, migrations, staging, commit, push, and merge are disabled.
- The only database operation is the fixed read-only Stage01 audit; it accepts no user-supplied path, SQL, or arguments.
- `sync_main` is a guarded fast-forward of the allowlisted phone integration branch and preserves untracked paths.
- Processed request IDs are stored in the Termux home directory.
