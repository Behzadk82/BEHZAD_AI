# Automatic two-way BEHZAD_AI synchronization

## Behavior
- The Termux device is the execution endpoint and owns the active SQLite database.
- Source changes made locally are committed and pushed to private GitHub.
- Source changes pushed to GitHub are fetched and rebased onto the phone's local branch.
- SQLite databases, every database backup, and project secrets are excluded from plaintext Git commits. They are packed into the complete project snapshot; each SQLite file is captured through SQLite's online backup API, then the archive is encrypted locally with age before upload.
- Project secrets are included only inside the encrypted snapshot. The private age identity stays under `~/.config/behzad-ai-sync/` on the device (mode 0600). Only the public recipient is committed.
- Snapshot restore is available with `python scripts/behzad_sync.py restore`. It decrypts into a separate staging folder and validates every SQLite file with `integrity_check` and `foreign_key_check`; it never overwrites the active project.
- Local source changes are committed before pulling remote updates. Automatic sync never runs `stash pop`; a rebase conflict stops with the local commit intact for controlled recovery. Tracked-file deletions are restored from HEAD and are never propagated automatically. No force-push or destructive reset is used.

## One-time device setup
Install Termux:Boot from the same trusted distribution as Termux, open it once, and run:
```bash
cd /storage/emulated/0/Download/BEHZAD_AI
python scripts/behzad_sync.py install
```
The installer performs an initial sync and then installs a Termux:Boot poller that checks GitHub every five minutes. Before each pull, safe local file additions/edits are committed; automatic tracked-file deletions are blocked. A conflicting rebase is left for controlled recovery rather than auto-applying a stash. Verify the JSON summary in `~/.config/behzad-ai-sync/sync.log`. To recover a snapshot from GitHub, run `python scripts/behzad_sync.py restore`; the restored copy is placed in a new staging folder under `$HOME`.

## Important boundaries
GitHub cannot wake an Android device that is offline or whose background process is stopped. Termux:Boot starts the poller after reboot; Android battery/background restrictions can still delay it. Sync is eventual, not instantaneous.
SQLite is a single-writer database, not a mergeable text file. This design transfers encrypted point-in-time snapshots; it never merges two divergent SQLite files. The phone's active database remains untouched by a GitHub pull. To restore a snapshot on a device, decrypt it to a staging directory and validate it before replacement.

## Encryption-key recovery
The private age identity is device-only and is not uploaded. Keep an offline copy in a password manager or other secure offline storage. If the phone and its private identity are both lost, GitHub's encrypted database snapshots cannot be decrypted. Never paste the private identity into chat or commit it to GitHub.
