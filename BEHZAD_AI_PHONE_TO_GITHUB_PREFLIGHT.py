#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import json
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime, timezone

PROJECT = Path("/storage/emulated/0/Download/BEHZAD_AI")
EXPECTED_BRANCH = "integration/github-to-phone-20261226_082255"
EXPECTED_REMOTE = "github.com/behzadk82/behzad_ai"

RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
OUT = Path.home() / "BEHZAD_AI_SYNC_REPORTS" / f"PHONE_TO_GITHUB_PREFLIGHT_{RUN_ID}"

ALLOWED_ROOTS = {
    "src", "tests", "docs", "dashboard",
    "static", "tools", "PROJECT_CONTROL",
}

ALLOWED_ROOT_FILES = {
    "README.md", "ROADMAP.md", "requirements.txt",
    "main.py", "cli.py", "run_all.py", "run_daily_update.py",
}

PROTECTED = {
    "PROJECT_CONTROL/MASTER_TASK_LIST.md",
    "docs/PROJECT_STATUS.md",
}

EXCLUDED_PARTS = {
    ".git", "__pycache__", ".pytest_cache",
    ".venv", "venv", "node_modules",
    "cache", "caches", "backups",
    "raw", "processed", "secrets",
}

EXCLUDED_SUFFIXES = {
    ".db", ".sqlite", ".sqlite3", ".wal", ".shm",
    ".pyc", ".pyo", ".zip", ".7z", ".rar",
    ".tar", ".gz", ".log",
}


class StopRun(Exception):
    pass


def safety():
    print("DATABASE_OPENED=NO")
    print("DATABASE_MODIFIED=NO")
    print("MASTER_TASK_LIST_MODIFIED=NO")
    print("GITHUB_MODIFIED=NO")
    print("FILES_STAGED=NO")
    print("COMMIT_CREATED=NO")
    print("PUSH_EXECUTED=NO")


def stop(message):
    raise StopRun(message)


def git(args, check=True, binary=False):
    result = subprocess.run(
        ["git"] + args,
        cwd=str(PROJECT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    if check and result.returncode != 0:
        error = os.fsdecode(result.stderr).strip()
        stop("GIT_ERROR: " + " ".join(args) + " | " + error)

    if binary:
        return result.stdout

    return os.fsdecode(result.stdout).strip()


def normalize_remote(value):
    value = value.strip().lower()

    if value.startswith("git@github.com:"):
        value = "github.com/" + value.split(":", 1)[1]
    elif value.startswith("ssh://git@github.com/"):
        value = value.replace(
            "ssh://git@github.com/", "github.com/", 1
        )
    elif value.startswith("https://"):
        value = value[len("https://"):]
    elif value.startswith("http://"):
        value = value[len("http://"):]

    value = value.rstrip("/")
    if value.endswith(".git"):
        value = value[:-4]

    return value


def get_git_paths(args):
    raw = git(args, binary=True)
    return {
        os.fsdecode(item)
        for item in raw.split(b"\0")
        if item
    }


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def classify(rel):
    path = Path(rel)

    if rel in PROTECTED:
        return False, "PROTECTED_FILE"

    if any(part.lower() in EXCLUDED_PARTS for part in path.parts):
        return False, "EXCLUDED_DIRECTORY"

    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False, "EXCLUDED_FILE_TYPE"

    lower = rel.lower()
    if lower.endswith((".env", ".pem", ".key", ".p12", ".pfx")):
        return False, "POSSIBLE_SECRET"

    if path.parts and path.parts[0] in ALLOWED_ROOTS:
        return True, "ALLOWLISTED_DIRECTORY"

    if len(path.parts) == 1 and path.name in ALLOWED_ROOT_FILES:
        return True, "ALLOWLISTED_ROOT_FILE"

    return False, "OUTSIDE_ALLOWLIST"


def main():
    if not PROJECT.is_dir():
        stop("PROJECT_NOT_FOUND: " + str(PROJECT))

    if not (PROJECT / ".git").exists():
        stop("GIT_REPOSITORY_NOT_FOUND")

    branch = git(["branch", "--show-current"])
    if branch != EXPECTED_BRANCH:
        stop(f"WRONG_BRANCH: {branch}")

    remote = git(["remote", "get-url", "origin"])
    if normalize_remote(remote) != EXPECTED_REMOTE:
        stop(f"WRONG_ORIGIN: {remote}")

    head = git(["rev-parse", "HEAD"])

    tracking = git(
        ["rev-parse", "--verify", "origin/main"],
        check=False,
    )
    if not tracking:
        stop("ORIGIN_MAIN_NOT_AVAILABLE")

    # -z prevents Git from quoting Persian, spaces, and unusual filenames.
    changed = get_git_paths([
        "diff", "--name-only", "-z", "HEAD"
    ])

    untracked = get_git_paths([
        "ls-files", "--others", "--exclude-standard", "-z"
    ])

    candidates = sorted(changed | untracked)

    approved = []
    rejected = []

    for rel in candidates:
        allowed, reason = classify(rel)
        full = PROJECT / rel

        try:
            if not full.is_file():
                rejected.append({
                    "path": rel,
                    "reason": "NOT_A_REGULAR_FILE",
                })
                continue

            if allowed:
                approved.append({
                    "path": rel,
                    "size": full.stat().st_size,
                    "sha256": file_hash(full),
                    "reason": reason,
                    "status": "CANDIDATE_ONLY",
                })
            else:
                rejected.append({
                    "path": rel,
                    "reason": reason,
                })

        except (OSError, ValueError) as exc:
            rejected.append({
                "path": rel,
                "reason": "PATH_READ_ERROR: " + str(exc),
            })

    # Keep the known local conflict excluded.
    approved = [
        item for item in approved
        if item["path"] not in PROTECTED
    ]

    OUT.mkdir(parents=True, exist_ok=True)

    report = {
        "run_id": RUN_ID,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "result": "PREFLIGHT_READY",
        "project": str(PROJECT),
        "branch": branch,
        "origin": remote,
        "local_head": head,
        "origin_main": tracking,
        "candidate_count": len(candidates),
        "approved_count": len(approved),
        "rejected_count": len(rejected),
        "approved_candidates": approved,
        "rejected_candidates": rejected,
        "database_opened": False,
        "database_modified": False,
        "master_task_list_modified": False,
        "github_modified": False,
        "files_staged": False,
        "commit_created": False,
        "push_executed": False,
    }

    json_path = OUT / "report.json"
    text_path = OUT / "report.txt"
    manifest_path = OUT / "approved_manifest.txt"

    json_path.write_text(
        json.dumps(report, ensure_ascii=True, indent=2),
        encoding="utf-8",
    )

    manifest_path.write_text(
        "".join(item["path"] + "\n" for item in approved),
        encoding="utf-8",
    )

    lines = [
        "BEHZAD_AI PHONE TO GITHUB PREFLIGHT",
        f"RUN_ID={RUN_ID}",
        "RESULT=PREFLIGHT_READY",
        f"BRANCH={branch}",
        f"ORIGIN={remote}",
        f"LOCAL_HEAD={head}",
        f"ORIGIN_MAIN={tracking}",
        f"TOTAL_CANDIDATES={len(candidates)}",
        f"APPROVED_CANDIDATES={len(approved)}",
        f"REJECTED={len(rejected)}",
        "",
        "APPROVED FILES:",
    ]

    lines.extend(item["path"] for item in approved)
    lines += ["", "REJECTED FILES:"]

    lines.extend(
        f'{item["path"]} | {item["reason"]}'
        for item in rejected
    )

    lines += [
        "",
        "DATABASE_OPENED=NO",
        "DATABASE_MODIFIED=NO",
        "MASTER_TASK_LIST_MODIFIED=NO",
        "GITHUB_MODIFIED=NO",
        "FILES_STAGED=NO",
        "COMMIT_CREATED=NO",
        "PUSH_EXECUTED=NO",
    ]

    text_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n===== PREFLIGHT COMPLETE =====")
    print("RESULT=PREFLIGHT_READY")
    print(f"RUN_ID={RUN_ID}")
    print(f"BRANCH={branch}")
    print(f"ORIGIN={remote}")
    print(f"TOTAL_CANDIDATES={len(candidates)}")
    print(f"APPROVED_CANDIDATES={len(approved)}")
    print(f"REJECTED={len(rejected)}")
    print(f"REPORT_JSON={json_path}")
    print(f"REPORT_TXT={text_path}")
    print(f"MANIFEST={manifest_path}")
    safety()
    print("PREFLIGHT_ONLY=YES")
    print("APPLY_AUTHORIZATION_REQUIRED=YES")


if __name__ == "__main__":
    try:
        main()
    except StopRun as exc:
        print(f"\nPREFLIGHT_STOPPED: {exc}")
        safety()
        sys.exit(2)
    except Exception as exc:
        print(f"\nPREFLIGHT_STOPPED: {type(exc).__name__}: {exc}")
        safety()
        sys.exit(2)
