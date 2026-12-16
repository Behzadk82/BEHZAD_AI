# Automatic two-way BEHZAD_AI synchronization

## Behavior
- The Termux device is the execution endpoint and owns the active SQLite database.
- Source changes made locally are committed and pushed to private GitHub.
- Source changes pushed to GitHub are fetched and rebased onto the phone's local branch.
- SQLite databases and every database backup are excluded from plaintext Git commits. They are packed into a complete project snapshot and encrypted locally with age before upload.
- The private age identity stays under `~/.config/behzad-ai-sync/` on the device (mode 0600). Only the public recipient is committed.
- Snapshot restore is never automatic over the active project. It must first be decrypted to staging, checked, and then deliberately promoted after SQLite integrity and foreign-key checks.
- Conflicts stop without reset/force-push/data deletion. Resolve the conflict, then the next cycle resumes.

## One-time device setup
Install Termux:Boot from the same trusted distribution as Termux, open it once, and run:
```bash
cd /storage/emulated/0/Download/BEHZAD_AI
python scripts/behzad_sync.py install
```
Then the boot service polls GitHub every five minutes. Run `python scripts/behzad_sync.py sync` once for the initial transfer and verify the JSON summary.

## Important boundaries
GitHub cannot wake an Android device that is offline or whose background process is stopped. Termux:Boot starts the poller after reboot; Android battery/background restrictions can still delay it. Sync is eventual, not instantaneous.
SQLite is a single-writer database, not a mergeable text file. This design transfers encrypted point-in-time snapshots; it never merges two divergent SQLite files. The phone's active database remains untouched by a GitHub pull. To restore a snapshot on a device, decrypt it to a staging directory and validate it before replacement.
