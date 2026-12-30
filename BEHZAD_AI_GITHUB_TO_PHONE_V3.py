#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import json
import shutil
import hashlib
import argparse
import subprocess
import datetime
from pathlib import Path

PROJECT = Path("/storage/emulated/0/Download/BEHZAD_AI").resolve()
HOME = Path.home()

RUN_ID = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
REPORT_DIR = HOME / "BEHZAD_AI_SYNC_REPORTS" / f"GITHUB_TO_PHONE_{RUN_ID}"
BACKUP_DIR = HOME / "BEHZAD_AI_SYNC_BACKUPS" / f"GITHUB_TO_PHONE_{RUN_ID}"

MAX_FILE_SIZE = 20 * 1024 * 1024

EXCLUDED_DIRS = {
    ".git", ".venv", "venv", "__pycache__",
    "node_modules", ".pytest_cache", ".mypy_cache",
    "_history", "_DOWNLOAD_UNIFIED"
}

EXCLUDED_ROOT_DIRS = {
    "data", "database", "logs", "cache",
    "backups", "reports", "archives"
}

EXCLUDED_EXTENSIONS = {
    ".db", ".sqlite", ".sqlite3", ".wal", ".shm",
    ".pyc", ".pyo", ".zip", ".7z", ".rar",
    ".tar", ".gz", ".xz", ".parquet"
}

ALLOWED_EXTENSIONS = {
    ".py", ".md", ".txt", ".json", ".yaml", ".yml",
    ".toml", ".ini", ".sh", ".html", ".css",
    ".js", ".sql", ".xml", ".csv"
}

PROTECTED_NAMES = {
    "MASTER_TASK_LIST.md",
    "MASTER_TASK_LIST_11_15.md",
    "MASTER_TASK_LIST_16_19.md"
}

REPORT = {
    "run_id": RUN_ID,
    "project": str(PROJECT),
    "mode": "DRY_RUN",
    "result": "STARTED",
    "local_branch": None,
    "local_head_before": None,
    "remote_head": None,
    "integration_branch": None,
    "planned_files": [],
    "applied_files": [],
    "unchanged_files": [],
    "conflicts": [],
    "excluded": [],
    "errors": [],
    "backup_dir": str(BACKUP_DIR),
    "database_opened": False,
    "database_modified": False,
    "master_task_list_modified": False,
    "commit_created": False,
    "push_executed": False
}

REPORT_DIR.mkdir(parents=True, exist_ok=True)


def save_report():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    (REPORT_DIR / "report.json").write_text(
        json.dumps(REPORT, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    lines = [
        "BEHZAD_AI GITHUB TO PHONE V3",
        f"RUN_ID={RUN_ID}",
        f"RESULT={REPORT['result']}",
        f"MODE={REPORT['mode']}",
        f"PROJECT={PROJECT}",
        f"LOCAL_BRANCH={REPORT['local_branch']}",
        f"LOCAL_HEAD_BEFORE={REPORT['local_head_before']}",
        f"REMOTE_HEAD={REPORT['remote_head']}",
        f"INTEGRATION_BRANCH={REPORT['integration_branch']}",
        f"PLANNED_FILES={len(REPORT['planned_files'])}",
        f"APPLIED_FILES={len(REPORT['applied_files'])}",
        f"CONFLICTS={len(REPORT['conflicts'])}",
        f"EXCLUDED={len(REPORT['excluded'])}",
        "DATABASE_OPENED=NO",
        "DATABASE_MODIFIED=NO",
        "MASTER_TASK_LIST_MODIFIED=NO",
        "COMMIT_CREATED=NO",
        "PUSH_EXECUTED=NO",
        "",
        "PLANNED FILES:"
    ]

    lines += REPORT["planned_files"]
    lines += ["", "APPLIED FILES:"]
    lines += REPORT["applied_files"]
    lines += ["", "CONFLICTS:"]
    lines += [str(x) for x in REPORT["conflicts"]]
    lines += ["", "EXCLUDED:"]
    lines += [str(x) for x in REPORT["excluded"]]
    lines += ["", "ERRORS:"]
    lines += REPORT["errors"]

    (REPORT_DIR / "report.txt").write_text(
        "\n".join(lines),
        encoding="utf-8"
    )


def stop(message):
    REPORT["result"] = "STOPPED"
    REPORT["errors"].append(str(message))
    save_report()
    raise RuntimeError(message)


def git(args, check=True):
    command = [
        "git",
        "-c", f"safe.directory={PROJECT}",
        "-C", str(PROJECT)
    ] + list(args)

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace"
    )

    if check and result.returncode != 0:
        stop(
            "GIT_ERROR: "
            + " ".join(command)
            + "\n"
            + result.stderr
        )

    return result


def sha256_file(path):
    h = hashlib.sha256()

    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)

    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def safe_path(rel):
    p = Path(rel)

    if p.is_absolute() or ".." in p.parts or not p.parts:
        return False

    if any(x in EXCLUDED_DIRS for x in p.parts):
        return False

    if p.parts[0] in EXCLUDED_ROOT_DIRS:
        return False

    if p.name in PROTECTED_NAMES:
        return False

    if "MASTER_TASK_LIST" in p.name:
        return False

    name = p.name.lower()

    if name.startswith(".env"):
        return False

    if any(word in name for word in (
        "secret", "credential", "private_key"
    )):
        return False

    if p.suffix.lower() in EXCLUDED_EXTENSIONS:
        return False

    if p.suffix.lower() not in ALLOWED_EXTENSIONS:
        return False

    return True


def remote_bytes(commit, rel):
    result = subprocess.run(
        [
            "git",
            "-c", f"safe.directory={PROJECT}",
            "-C", str(PROJECT),
            "show",
            f"{commit}:{rel}"
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"REMOTE_READ_FAILED: {rel}: "
            + result.stderr.decode("utf-8", "replace")
        )

    return result.stdout


def remote_regular_file(commit, rel):
    result = git(
        ["ls-tree", commit, "--", rel],
        check=False
    )

    line = result.stdout.strip()

    return (
        line.startswith("100644 ")
        or line.startswith("100755 ")
    )


def local_dirty(rel):
    result = git(
        ["diff", "--quiet", "HEAD", "--", rel],
        check=False
    )

    return result.returncode != 0


def checked_local_path(rel):
    target = PROJECT / rel

    if target.is_symlink():
        raise RuntimeError(f"LOCAL_SYMLINK_BLOCKED: {rel}")

    resolved = target.resolve()

    try:
        resolved.relative_to(PROJECT)
    except ValueError:
        raise RuntimeError(f"PATH_ESCAPE_BLOCKED: {rel}")

    return target


def backup_file(target, rel):
    if not target.exists():
        return None

    if not target.is_file():
        raise RuntimeError(f"BACKUP_NOT_REGULAR_FILE: {rel}")

    dest = BACKUP_DIR / rel
    dest.parent.mkdir(parents=True, exist_ok=True)

    shutil.copy2(target, dest)

    return {
        "path": rel,
        "backup": str(dest),
        "sha256": sha256_file(dest)
    }


def atomic_write(target, data):
    target.parent.mkdir(parents=True, exist_ok=True)

    temp = target.with_name(
        target.name + ".behzad_tmp_" + RUN_ID
    )

    try:
        with open(temp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())

        os.replace(temp, target)

    finally:
        if temp.exists():
            temp.unlink()


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply eligible GitHub changes to phone"
    )

    args = parser.parse_args()

    if args.apply:
        REPORT["mode"] = "APPLY"

    if not PROJECT.is_dir():
        stop(f"PROJECT_NOT_FOUND: {PROJECT}")

    if not (PROJECT / ".git").exists():
        stop("GIT_REPOSITORY_NOT_FOUND")

    if shutil.which("git") is None:
        stop("GIT_NOT_INSTALLED")

    remote = git(["remote", "get-url", "origin"]).stdout.strip()

    if "github.com" not in remote.lower():
        stop("ORIGIN_IS_NOT_GITHUB")

    if "behzadk82/behzad_ai" not in remote.lower():
        stop("UNEXPECTED_GITHUB_REPOSITORY: " + remote)

    branch = git(["branch", "--show-current"]).stdout.strip()

    if not branch:
        stop("DETACHED_HEAD_NOT_ALLOWED")

    REPORT["local_branch"] = branch

    head = git(["rev-parse", "HEAD"]).stdout.strip()
    REPORT["local_head_before"] = head

    print("LOCAL_BRANCH =", branch)
    print("LOCAL_HEAD =", head)

    # Fetch only origin/main. No pull, merge or reset.
    print("\nFETCHING origin/main ...")

    git(["fetch", "--no-tags", "origin", "main"])

    remote_head = git(
        ["rev-parse", "refs/remotes/origin/main"]
    ).stdout.strip()

    REPORT["remote_head"] = remote_head

    print("REMOTE_HEAD =", remote_head)

    # Compare local and remote trees.
    result = git([
        "diff",
        "--name-only",
        "-z",
        head,
        remote_head
    ])

    changed_paths = [
        x for x in result.stdout.split("\0") if x
    ]

    payloads = []

    for rel in changed_paths:

        if not safe_path(rel):
            REPORT["excluded"].append(rel)
            continue

        if not remote_regular_file(remote_head, rel):
            REPORT["excluded"].append(
                rel + " :: NOT_REMOTE_REGULAR_FILE"
            )
            continue

        target = checked_local_path(rel)

        if target.exists() and not target.is_file():
            REPORT["conflicts"].append(
                rel + " :: LOCAL_NOT_REGULAR_FILE"
            )
            continue

        if local_dirty(rel):
            REPORT["conflicts"].append(
                rel + " :: LOCAL_MODIFICATION_PRESERVED"
            )
            continue

        data = remote_bytes(remote_head, rel)

        if len(data) > MAX_FILE_SIZE:
            REPORT["excluded"].append(
                rel + " :: FILE_TOO_LARGE"
            )
            continue

        remote_hash = sha256_bytes(data)

        if target.exists():
            if sha256_file(target) == remote_hash:
                REPORT["unchanged_files"].append(rel)
                continue

        REPORT["planned_files"].append(rel)

        payloads.append({
            "rel": rel,
            "target": target,
            "data": data,
            "sha256": remote_hash
        })

    if not args.apply:
        REPORT["result"] = "DRY_RUN_READY"
        save_report()

        print("\n===== DRY RUN COMPLETE =====")
        print("PLANNED_FILES =", len(payloads))
        print("CONFLICTS =", len(REPORT["conflicts"]))
        print("EXCLUDED =", len(REPORT["excluded"]))
        print("REPORT =", REPORT_DIR / "report.txt")
        print("REPORT_JSON =", REPORT_DIR / "report.json")
        print("DATABASE_OPENED=NO")
        print("DATABASE_MODIFIED=NO")
        print("MASTER_TASK_LIST_MODIFIED=NO")
        print("PHONE_MODIFIED=NO")
        print("GITHUB_MODIFIED=NO")
        print("COMMIT_CREATED=NO")
        print("PUSH_EXECUTED=NO")
        print("APPLY_FLAG_REQUIRED=YES")
        return

    if not payloads:
        REPORT["result"] = "NOTHING_TO_APPLY"
        save_report()
        print("NOTHING_TO_APPLY")
        return

    # Create a separate branch without switching away from current files.
    integration_branch = (
        "integration/github-to-phone-" + RUN_ID
    )

    exists = git(
        ["show-ref", "--verify", "--quiet",
         f"refs/heads/{integration_branch}"],
        check=False
    )

    if exists.returncode == 0:
        stop("INTEGRATION_BRANCH_ALREADY_EXISTS")

    print("\nCREATING INTEGRATION BRANCH ...")

    git(["switch", "-c", integration_branch])

    REPORT["integration_branch"] = integration_branch

    # Backup all target files before any write.
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    manifest = []

    for item in payloads:
        info = backup_file(
            item["target"],
            item["rel"]
        )

        if info:
            manifest.append(info)

    (BACKUP_DIR / "backup_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    # Recheck protected files before applying.
    protected_hashes = {}

    for name in PROTECTED_NAMES:
        p = PROJECT / "PROJECT_CONTROL" / name
        if p.is_file():
            protected_hashes[str(p)] = sha256_file(p)

    for item in payloads:
        atomic_write(item["target"], item["data"])

        if sha256_file(item["target"]) != item["sha256"]:
            stop("POST_WRITE_HASH_MISMATCH: " + item["rel"])

        REPORT["applied_files"].append(item["rel"])

    for path, old_hash in protected_hashes.items():
        if sha256_file(Path(path)) != old_hash:
            stop("PROTECTED_MASTER_LIST_HASH_CHANGED")

    REPORT["result"] = "APPLIED_TO_PHONE_INTEGRATION_BRANCH"
    save_report()

    print("\n===== APPLY COMPLETE =====")
    print("INTEGRATION_BRANCH =", integration_branch)
    print("APPLIED_FILES =", len(REPORT["applied_files"]))
    print("CONFLICTS =", len(REPORT["conflicts"]))
    print("BACKUP_DIR =", BACKUP_DIR)
    print("REPORT =", REPORT_DIR / "report.txt")
    print("DATABASE_OPENED=NO")
    print("DATABASE_MODIFIED=NO")
    print("MASTER_TASK_LIST_MODIFIED=NO")
    print("GITHUB_MODIFIED=NO")
    print("COMMIT_CREATED=NO")
    print("PUSH_EXECUTED=NO")


if __name__ == "__main__":
    try:
        main()

    except Exception as exc:
        REPORT["result"] = "STOPPED"
        REPORT["errors"].append(
            f"{type(exc).__name__}: {exc}"
        )
        save_report()

        print("\nFATAL:", type(exc).__name__, str(exc))
        print("REPORT =", REPORT_DIR / "report.txt")
        print("DATABASE_OPENED=NO")
        print("DATABASE_MODIFIED=NO")
        print("MASTER_TASK_LIST_MODIFIED=NO")
        print("COMMIT_CREATED=NO")
        print("PUSH_EXECUTED=NO")

        sys.exit(1)
