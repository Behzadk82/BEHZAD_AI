#!/usr/bin/env python3
"""BEHZAD_AI Termux Bridge v2: restricted GitHub command queue.

Issue #39 commands:
BEHZAD_BRIDGE {"id":"unique-id","op":"status"}
Allowed: status, git_snapshot, python_env, audit_task_list, stage08_profile, sync_main, stage01_diagnostic, stage01_db_readonly_audit.
No arbitrary shell, database writes, migrations, staging, commit, push, or merge to main. One fixed read-only SQLite audit is allowlisted.
sync_main is a guarded fast-forward of the phone integration branch only.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OWNER = "Behzadk82"
REPO = "BEHZAD_AI"
ISSUE = 39
API = "https://api.github.com"
PREFIX = "BEHZAD_BRIDGE "
STATE = Path.home() / ".behzad_ai_bridge_state.json"
POLL_SECONDS = 15
MAX_COMMENT = 8000
EXPECTED_PROJECT = Path("/storage/emulated/0/Download/BEHZAD_AI")
EXPECTED_BRANCH = "integration/phone-main-sync-20261226"
EXPECTED_REMOTE = "https://github.com/Behzadk82/BEHZAD_AI.git"
TASK_CANDIDATE = "PROJECT_CONTROL/RECOVERY_CANDIDATES/MASTER_TASK_LIST_240_CANDIDATE.md"
TASK_SHA256 = "7408e4456f5c0ee2679a4d28695962e495aa5f3820b5591f46411e3e7e91ef9c"
EXPECTED_DATABASE = "database/behzad_ai.sqlite3"
STAGE08_PINNED_FILES = {
    "scripts/stage08_market_data_preflight.py": "b407de40c0f3b01dcec8d18bfc3dea4cbec772c0",
    "src/ai_ecosystem/source_readiness.py": "30eb9a80deaf43eecb6446eeafc940f56715c175",
    "src/core/database.py": "4ebafefa4a8e3aa89c13f2f42920ce66e936df60",
    "src/core/config.py": "ac49846bfdfc43560979404a61bfcec054a23e6d",
}

def stop(message: str) -> None:
    raise RuntimeError(message)

def gh_token() -> str:
    p = subprocess.run(["gh", "auth", "token"], check=True, capture_output=True, text=True, timeout=15)
    token = p.stdout.strip()
    if not token:
        stop("GITHUB_TOKEN_EMPTY")
    return token

def api(token: str, path: str, method: str = "GET", payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "BEHZAD_AI-Termux-Bridge/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            raw = response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        detail = e.read(1000).decode("utf-8", "replace")
        raise RuntimeError(f"GITHUB_HTTP_{e.code}: {detail}") from e

def load_state():
    if not STATE.exists():
        return {"last_comment_id": 0, "processed": []}
    try:
        obj = json.loads(STATE.read_text(encoding="utf-8"))
        if not isinstance(obj, dict):
            raise ValueError("state is not an object")
        obj.setdefault("last_comment_id", 0)
        obj.setdefault("processed", [])
        return obj
    except Exception as exc:
        stop(f"STATE_FILE_INVALID; preserved; {exc}")

def save_state(state):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(STATE)

def find_repo(start: Path) -> Path:
    p = start.resolve()
    for candidate in (p, *p.parents):
        if (candidate / ".git").exists():
            return candidate
    stop("PROJECT_GIT_REPOSITORY_NOT_FOUND")

def git(repo: Path, *args: str, check=True) -> str:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                       text=True, timeout=60)
    if check and p.returncode:
        stop("GIT_FAILED: " + " ".join(args) + ": " + (p.stderr.strip() or str(p.returncode)))
    return p.stdout.strip() if p.returncode == 0 else ""

def snapshot(repo: Path):
    status = git(repo, "status", "--porcelain=v1")
    lines = [x for x in status.splitlines() if x.strip()]
    return {
        "project": str(repo),
        "branch": git(repo, "branch", "--show-current"),
        "head": git(repo, "rev-parse", "HEAD"),
        "upstream": git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False),
        "worktree_entries": len(lines),
        "tracked_changes": sum(1 for x in lines if x[0:2] != "??"),
        "untracked_paths": sum(1 for x in lines if x[0:2] == "??"),
        "git_status_mode": "read-only"
    }

def extract_task_ids(text: str):
    # The canonical task entries use ASCII IDs. Persian-numbered execution rules
    # after item 240 are not part of the 240 primary tasks.
    return [int(m.group(1)) for m in re.finditer(r"(?m)^\s*([0-9]{1,3})[.)]\s+", text)]


def audit_task_list(repo: Path):
    path = repo / TASK_CANDIDATE
    if not path.is_file():
        return {"op": "audit_task_list", "status": "NOT_PRESENT", "path": str(path)}
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    # Section 19 contains separately numbered execution rules (1..11),
    # not main tasks. Exclude it before parsing the 240 task entries.
    rules_heading = re.search(r"(?m)^##\s+(?:19|۱۹)\.\s+", text)
    task_text = text[:rules_heading.start()] if rules_heading else text
    ids = [int(m.group(1)) for m in re.finditer(r"(?m)^\s*([0-9۰-۹]{1,3})[.)]\s+", task_text)]
    unique = sorted(set(ids))
    expected = list(range(1, 241))
    return {
        "op": "audit_task_list",
        "path": str(path),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "expected_sha256_match": hashlib.sha256(raw).hexdigest() == TASK_SHA256,
        "numbered_items": len(ids),
        "unique_ids": len(unique),
        "ids_1_to_240_complete": unique == expected and len(ids) == 240,
        "canonical_promotion": "NOT_PERFORMED",
        "control_file_overwrite": "NOT_PERFORMED"
    }

def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def file_metadata(path: Path):
    if not path.exists():
        return {"exists": False}
    stat = path.stat()
    return {"exists": True, "size": stat.st_size,
            "mtime_ns": stat.st_mtime_ns, "inode": getattr(stat, "st_ino", None)}


def stage08_profile_summary(report: dict):
    daily = report.get("daily_history") or {}
    return {
        "status": report.get("status"),
        "observation_count": report.get("observation_count"),
        "source_group_count": report.get("source_group_count"),
        "history_record_count": report.get("history_record_count"),
        "daily_history_table_available": daily.get("table_available"),
        "daily_history_field_coverage": daily.get("field_coverage"),
        "quality_status_distribution": daily.get("quality_status_distribution"),
        "adjustment_status_distribution": daily.get("adjustment_status_distribution"),
        "daily_history_group_count": len(daily.get("groups") or []),
        "database_health": report.get("database_health"),
        "read_only": report.get("read_only") is True and daily.get("read_only", True) is True and report.get("writes_performed") is False,
        "writes_performed": report.get("writes_performed"),
        "training_performed": report.get("training_performed"),
        "training_eligible": report.get("training_eligible"),
        "target_selection": report.get("target_selection"),
        "integrity_check_performed": report.get("integrity_check_performed"),
        "synthetic_data_used": report.get("synthetic_data_used"),
    }


def stage08_profile(repo: Path):
    if repo.resolve() != EXPECTED_PROJECT.resolve():
        stop("PROJECT_PATH_NOT_ALLOWLISTED")
    database = repo / EXPECTED_DATABASE
    if database.is_symlink() or not database.is_file():
        stop("EXPECTED_OPERATIONAL_DATABASE_NOT_FOUND_OR_IS_SYMLINK")
    script = repo / "scripts/stage08_market_data_preflight.py"
    if not script.is_file():
        stop("STAGE08_PROFILER_SCRIPT_NOT_FOUND")

    verified = {}
    for relative, expected in STAGE08_PINNED_FILES.items():
        path = repo / relative
        if not path.is_file() or path.is_symlink():
            stop("STAGE08_PINNED_FILE_MISSING_OR_SYMLINK: " + relative)
        actual = git_blob_sha(path.read_bytes())
        verified[relative] = actual
        if actual != expected:
            stop("STAGE08_PINNED_FILE_SHA_MISMATCH: " + relative)

    db_before = file_metadata(database)
    wal_path = Path(str(database) + "-wal")
    shm_path = Path(str(database) + "-shm")
    wal_before = file_metadata(wal_path)
    shm_before = file_metadata(shm_path)

    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    command = [
        sys.executable, str(script), "--database", str(database),
        "--sample-limit", "100", "--numeric-coverage-threshold", "0.8",
    ]
    try:
        completed = subprocess.run(
            command, cwd=str(repo), capture_output=True, text=True,
            timeout=900, env=env,
        )
    except subprocess.TimeoutExpired:
        stop("STAGE08_PROFILE_TIMEOUT_900_SECONDS")
    if completed.returncode != 0:
        stop("STAGE08_PROFILE_FAILED: " + (completed.stderr or completed.stdout)[-2500:])
    try:
        report = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        stop("STAGE08_PROFILE_JSON_INVALID: " + str(exc))

    db_after = file_metadata(database)
    wal_after = file_metadata(wal_path)
    shm_after = file_metadata(shm_path)
    db_unchanged = db_before == db_after
    sidecars_unchanged = wal_before == wal_after and shm_before == shm_after
    summary = stage08_profile_summary(report)
    return {
        "op": "stage08_profile",
        "result": "SUCCESS",
        "database_path": str(database),
        "database_bytes": db_before.get("size"),
        "database_file_metadata_unchanged": db_unchanged,
        "wal_metadata_before": wal_before,
        "wal_metadata_after": wal_after,
        "shm_metadata_before": shm_before,
        "shm_metadata_after": shm_after,
        "sidecar_metadata_unchanged": sidecars_unchanged,
        "pinned_code_sha": verified,
        "profile": summary,
        "profile_json_sha256": hashlib.sha256(completed.stdout.encode("utf-8")).hexdigest(),
        "profile_json_bytes": len(completed.stdout.encode("utf-8")),
        "database_access": "READ_ONLY_FIXED_STAGE08_PROFILER",
        "database_modified": "NO" if db_unchanged and summary["writes_performed"] is False else "REVIEW_REQUIRED",
        "database_sidecars_modified": "NO" if sidecars_unchanged else "METADATA_CHANGED_REVIEW_REQUIRED",
        "arbitrary_shell": "DISABLED",
        "project_files_modified": "NO",
        "stderr_excerpt": completed.stderr[-1000:],
    }



def sync_main(repo: Path):
    if repo != EXPECTED_PROJECT.resolve():
        stop("PROJECT_PATH_NOT_ALLOWLISTED")
    branch = git(repo, "branch", "--show-current")
    if branch != EXPECTED_BRANCH:
        stop("BRANCH_NOT_ALLOWLISTED: " + branch)
    remote = git(repo, "remote", "get-url", "origin")
    if remote.rstrip("/") not in (EXPECTED_REMOTE, EXPECTED_REMOTE[:-4], "git@github.com:Behzadk82/BEHZAD_AI.git", "git@github.com:Behzadk82/BEHZAD_AI"):
        stop("ORIGIN_URL_NOT_ALLOWLISTED: " + remote)
    status = git(repo, "status", "--porcelain=v1")
    dirty_tracked = [x for x in status.splitlines() if x.strip() and x[:2] != "??"]
    if dirty_tracked:
        stop("TRACKED_WORKTREE_NOT_CLEAN; no fetch/merge performed")
    for marker in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply"):
        if (repo / ".git" / marker).exists():
            stop("GIT_OPERATION_IN_PROGRESS: " + marker)
    old_head = git(repo, "rev-parse", "HEAD")
    git(repo, "fetch", "--no-tags", "origin", "main")
    target = git(repo, "rev-parse", "refs/remotes/origin/main")
    changed = git(repo, "diff", "--name-only", old_head, target).splitlines()
    blocked = [p for p in changed if re.search(
        r"(^|/)(\.env|secrets?)(/|$)|\.(db|sqlite|sqlite3)(-|\.|$)|-(wal|shm)$|(^|/)(runtime|cache|checkpoints?)/",
        p, re.I)]
    if blocked:
        stop("REMOTE_DIFF_CONTAINS_PROTECTED_PATHS: " + ", ".join(blocked[:20]))
    ancestor = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", old_head, target],
                              capture_output=True)
    if ancestor.returncode != 0:
        stop("NON_FAST_FORWARD_DIVERGENCE; local branch preserved")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = "backup/bridge-v2-before-sync-" + stamp
    git(repo, "branch", backup, old_head)
    if old_head != target:
        git(repo, "merge", "--ff-only", target)
    new_head = git(repo, "rev-parse", "HEAD")
    if new_head != target:
        stop("POST_SYNC_HEAD_MISMATCH")
    after = snapshot(repo)
    if after["tracked_changes"] != 0:
        stop("POST_SYNC_TRACKED_WORKTREE_NOT_CLEAN")
    return {
        "op": "sync_main",
        "result": "SUCCESS" if old_head != target else "ALREADY_CURRENT",
        "old_head": old_head,
        "new_head": new_head,
        "backup_ref": backup,
        "remote_changed_files": len(changed),
        "protected_paths_in_remote_diff": blocked,
        "untracked_paths_preserved": after["untracked_paths"],
        "post_sync": after,
        "database_access": "NOT_PERFORMED",
        "database_modified": "NO",
        "tests_executed": "NO",
        "commit_created": "NO",
        "push_executed": "NO"
    }

def stage01_diagnostic(repo: Path, command: dict):
    if set(command) != {"id", "op"}:
        stop("STAGE01_DIAGNOSTIC_ACCEPTS_NO_ARGUMENTS")
    script = repo / "scripts" / "termux_bridge" / "stage01_readonly_diagnostic.py"
    if not script.is_file():
        stop("STAGE01_DIAGNOSTIC_SCRIPT_NOT_FOUND")
    p = subprocess.run([sys.executable, str(script)], cwd=str(repo),
                       capture_output=True, text=True, timeout=120)
    output = (p.stdout or "").strip()
    if not output:
        stop("STAGE01_DIAGNOSTIC_EMPTY_OUTPUT: " + (p.stderr or "")[:1000])
    try:
        result = json.loads(output.splitlines()[-1])
    except Exception:
        stop("STAGE01_DIAGNOSTIC_INVALID_OUTPUT: " + output[:1000])
    result["exit_code"] = p.returncode
    if p.stderr:
        result["stderr"] = p.stderr[-1000:]
    return result

def stage01_db_readonly_audit(repo: Path, command: dict):
    if set(command) != {"id", "op"}:
        stop("STAGE01_DB_READONLY_AUDIT_ACCEPTS_NO_ARGUMENTS")
    script = repo / "scripts" / "termux_bridge" / "stage01_db_readonly_audit.py"
    if not script.is_file():
        stop("STAGE01_DB_READONLY_AUDIT_SCRIPT_NOT_FOUND")
    p = subprocess.run([sys.executable, str(script)], cwd=str(repo),
                       capture_output=True, text=True, timeout=300)
    output = (p.stdout or "").strip()
    if not output:
        stop("STAGE01_DB_READONLY_AUDIT_EMPTY_OUTPUT: " + (p.stderr or "")[:1000])
    try:
        result = json.loads(output.splitlines()[-1])
    except Exception:
        stop("STAGE01_DB_READONLY_AUDIT_INVALID_OUTPUT: " + output[:1000])
    result["exit_code"] = p.returncode
    if p.stderr:
        result["stderr"] = p.stderr[-1000:]
    return result

def execute(repo: Path, command: dict):
    op = command.get("op")
    if op == "stage01_diagnostic":
        return stage01_diagnostic(repo, command)
    if op == "stage01_db_readonly_audit":
        return stage01_db_readonly_audit(repo, command)
    if op == "status":
        return {"op": op, "cwd": str(Path.cwd()), "device": platform.node(),
                "system": platform.platform(), "python": sys.version.split()[0],
                "git": snapshot(repo), "database_access": "NOT_PERFORMED"}
    if op == "git_snapshot":
        return {"op": op, "git": snapshot(repo), "database_access": "NOT_PERFORMED"}
    if op == "python_env":
        return {"op": op, "python": sys.version, "executable": sys.executable,
                "platform": platform.platform(), "cwd": str(Path.cwd()),
                "database_access": "NOT_PERFORMED"}
    if op == "audit_task_list":
        return audit_task_list(repo)
    if op == "stage08_profile":
        return stage08_profile(repo)
    if op == "sync_main":
        return sync_main(repo)
    return {"error": "OPERATION_NOT_ALLOWED",
            "allowed": ["status", "git_snapshot", "python_env", "audit_task_list", "sync_main", "stage01_diagnostic", "stage01_db_readonly_audit"]}

def post_result(token: str, request_id: str, result: dict):
    body = "BEHZAD_BRIDGE_RESULT " + request_id + "\n"
    body += json.dumps(result, ensure_ascii=False, indent=2)[:MAX_COMMENT]
    api(token, f"/repos/{OWNER}/{REPO}/issues/{ISSUE}/comments", "POST", {"body": body})

def parse_command(body: str):
    for line in body.splitlines():
        line = line.strip()
        if line.startswith(PREFIX):
            try:
                value = json.loads(line[len(PREFIX):])
                if isinstance(value, dict) and isinstance(value.get("id"), str):
                    return value
            except json.JSONDecodeError:
                return None
    return None

def run(repo: Path, once: bool):
    token = gh_token()
    state = load_state()
    print(f"BRIDGE=READY_V2 ISSUE={ISSUE} PROJECT={repo}")
    print("ALLOWED=status,git_snapshot,python_env,audit_task_list,sync_main,stage01_diagnostic,stage01_db_readonly_audit")
    print("DATABASE_ACCESS=READ_ONLY_AUDIT_ONLY")
    print("ARBITRARY_SHELL=DISABLED")
    while True:
        try:
            comments = api(token, f"/repos/{OWNER}/{REPO}/issues/{ISSUE}/comments?per_page=100")
            comments = sorted(comments, key=lambda x: int(x.get("id", 0)))
            for item in comments:
                cid = int(item.get("id", 0))
                if cid <= int(state["last_comment_id"]):
                    continue
                state["last_comment_id"] = cid
                author = (item.get("user") or {}).get("login", "")
                command = parse_command(item.get("body", ""))
                if author == OWNER and command:
                    request_id = command["id"][:100]
                    if request_id not in state["processed"]:
                        try:
                            result = execute(repo, command)
                        except Exception as exc:
                            result = {"error": type(exc).__name__, "message": str(exc)[:1500],
                                      "operation": command.get("op"), "changes_applied": "NO"}
                        post_result(token, request_id, result)
                        state["processed"].append(request_id)
                        state["processed"] = state["processed"][-500:]
                        print(f"COMMAND_COMPLETED={request_id} OP={command.get('op')}")
                save_state(state)
            if once:
                print("BRIDGE_ONCE=COMPLETE")
                return
            time.sleep(POLL_SECONDS)
        except KeyboardInterrupt:
            print("\nBRIDGE=STOPPED_BY_USER")
            return
        except Exception as exc:
            print(f"BRIDGE_RETRY={type(exc).__name__}: {exc}", file=sys.stderr)
            if once:
                raise
            time.sleep(POLL_SECONDS)

def main():
    parser = argparse.ArgumentParser(description="Restricted BEHZAD_AI GitHub-to-Termux bridge v2")
    parser.add_argument("--project", default=".")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    repo = find_repo(Path(args.project))
    run(repo, args.once)

if __name__ == "__main__":
    main()
