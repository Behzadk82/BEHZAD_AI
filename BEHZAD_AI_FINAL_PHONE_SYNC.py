#!/usr/bin/env python3
import os
import sys
import json
import shutil
import hashlib
import subprocess
import sqlite3
from pathlib import Path
from datetime import datetime
from urllib.parse import quote

PROJECT = Path("/storage/emulated/0/Download/BEHZAD_AI")
HOME = Path.home()
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
REPORT_DIR = HOME / "BEHZAD_AI_SYNC_REPORTS" / f"FINAL_SYNC_{STAMP}"
BACKUP_DIR = HOME / "BEHZAD_AI_SYNC_BACKUPS"
REPORT_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

REPORT = REPORT_DIR / "report.json"
LOG = []

def record(k, v):
    LOG.append({k: v})
    print(f"{k}={v}", flush=True)

def git(*args, check=True):
    p = subprocess.run(
        ["git", *args],
        cwd=PROJECT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT
    )
    if p.stdout.strip():
        print(p.stdout.strip())
    if check and p.returncode != 0:
        raise RuntimeError(
            f"GIT_FAILED: {' '.join(args)}; exit={p.returncode}"
        )
    return p

def save_report(result):
    data = {
        "timestamp": STAMP,
        "project": str(PROJECT),
        "result": result,
        "events": LOG
    }
    REPORT.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    record("REPORT", REPORT)

def inspect_database():
    candidates = [
        PROJECT / "database" / "behzad_ai.sqlite3",
        PROJECT / "database" / "behzad_ai.db",
        PROJECT / "data" / "behzad_ai.db",
    ]

    found = []
    for p in candidates:
        if p.is_file():
            try:
                with p.open("rb") as f:
                    if f.read(16) == b"SQLite format 3\x00":
                        found.append(p)
            except OSError:
                pass

    if len(found) != 1:
        record("DATABASE_STATUS", "STOP_MULTIPLE_OR_NO_DATABASE")
        record("DATABASE_CANDIDATES", [str(x) for x in found])
        return

    db = found[0]
    uri = "file:" + quote(str(db)) + "?mode=ro"

    before = {
        "path": str(db),
        "size": db.stat().st_size,
        "mtime_ns": db.stat().st_mtime_ns
    }

    con = sqlite3.connect(uri, uri=True, timeout=10)
    try:
        version = con.execute("PRAGMA user_version").fetchone()[0]
        tables = con.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name"
        ).fetchall()

        record("DATABASE_PATH", db)
        record("DATABASE_SIZE_BYTES", before["size"])
        record("DATABASE_USER_VERSION", version)
        record("DATABASE_TABLE_COUNT", len(tables))
        record("DATABASE_OPEN_MODE", "READ_ONLY")
    finally:
        con.close()

    after = {
        "size": db.stat().st_size,
        "mtime_ns": db.stat().st_mtime_ns
    }

    unchanged = (
        before["size"] == after["size"]
        and before["mtime_ns"] == after["mtime_ns"]
    )
    record("DATABASE_FILE_METADATA_UNCHANGED", "YES" if unchanged else "NO")

    if not unchanged:
        raise RuntimeError("DATABASE_METADATA_CHANGED_UNEXPECTEDLY")

def main():
    if not PROJECT.is_dir():
        raise RuntimeError("PROJECT_DIRECTORY_NOT_FOUND")

    os.chdir(PROJECT)

    if not (PROJECT / ".git").exists():
        raise RuntimeError("GIT_REPOSITORY_NOT_FOUND")

    remote = git("remote", "get-url", "origin").stdout.strip()
    if "Behzadk82/BEHZAD_AI" not in remote:
        raise RuntimeError("UNEXPECTED_ORIGIN: " + remote)

    record("PROJECT", PROJECT)
    record("ORIGIN", remote)

    status = git("status", "--porcelain", "--untracked-files=normal").stdout
    if status.strip():
        record("RESULT", "STOPPED_DIRTY_WORKTREE")
        record("WORKTREE_STATUS", status)
        raise RuntimeError(
            "LOCAL_CHANGES_EXIST; no switch or overwrite performed"
        )

    current = git("branch", "--show-current").stdout.strip()
    record("BRANCH_BEFORE", current)

    bundle = BACKUP_DIR / f"BEHZAD_AI_BEFORE_SYNC_{STAMP}.bundle"
    git("bundle", "create", str(bundle), "--all")
    record("GIT_BACKUP", bundle)

    git("fetch", "origin", "main")
    record("FETCH", "SUCCESS")

    branches = git("branch", "--list", "main").stdout.strip()
    if not branches:
        raise RuntimeError("LOCAL_MAIN_BRANCH_NOT_FOUND")

    if current != "main":
        git("switch", "main")
        record("SWITCHED_TO", "main")

    ancestor = git(
        "merge-base", "--is-ancestor", "HEAD", "origin/main",
        check=False
    )

    if ancestor.returncode != 0:
        record("FAST_FORWARD", "NOT_POSSIBLE")
        record("RESULT", "STOPPED_DIVERGED_HISTORY")
        raise RuntimeError(
            "Local main and GitHub main have diverged. "
            "No merge/rebase/reset was attempted."
        )

    git("merge", "--ff-only", "origin/main")
    record("FAST_FORWARD", "SUCCESS")

    head = git("rev-parse", "HEAD").stdout.strip()
    remote_head = git("rev-parse", "origin/main").stdout.strip()
    record("LOCAL_HEAD_AFTER", head)
    record("REMOTE_HEAD", remote_head)

    if head != remote_head:
        raise RuntimeError("HEAD_VERIFICATION_FAILED")

    inspect_database()

    final_status = git(
        "status", "--short", "--untracked-files=normal"
    ).stdout.strip()
    record("FINAL_WORKTREE_STATUS", final_status or "CLEAN")
    record("DATABASE_MODIFIED", "NO")
    record("DATABASE_MIGRATION", "NOT_RUN")
    record("MASTER_TASK_LIST_MANUALLY_EDITED", "NO")
    record("FORCE_PUSH", "NO")
    record("RESULT", "SUCCESS")

    save_report("SUCCESS")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        record("ERROR", str(e))
        record("RESULT", "STOPPED_SAFE")
        save_report("STOPPED_SAFE")
        sys.exit(2)
