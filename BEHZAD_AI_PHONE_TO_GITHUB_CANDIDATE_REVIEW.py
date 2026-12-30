#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from datetime import datetime

PROJECT = Path("/storage/emulated/0/Download/BEHZAD_AI")
BRANCH_EXPECTED = "integration/github-to-phone-20261226_082255"

FILES = [
    "PROJECT_CONTROL/CURRENT_EXECUTION_STATE.md",
    "PROJECT_CONTROL/PHASE_STATUS.md",
    "docs/CHANGELOG.md",
    "docs/FINAL_REPORT.txt",
    "docs/HANDOVER.md",
    "docs/PHASE08_SOURCE_READINESS.md",
    "requirements.txt",
    "src/ai_ecosystem/source_readiness.py",
    "src/data/service.py",
    "tests/test_stage08_source_readiness.py",
    "tests/test_tsetmc_market_watch_price_semantics.py",
]

RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
OUT = Path.home() / "BEHZAD_AI_SYNC_REPORTS" / f"CANDIDATE_REVIEW_{RUN_ID}"


def git(args):
    p = subprocess.run(
        ["git"] + args,
        cwd=PROJECT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if p.returncode != 0:
        raise RuntimeError(
            "GIT ERROR: " + " ".join(args) + "\n" +
            p.stderr.decode("utf-8", "replace")
        )
    return p.stdout


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    if not PROJECT.is_dir() or not (PROJECT / ".git").exists():
        raise RuntimeError("PROJECT_OR_GIT_NOT_FOUND")

    branch = git(["branch", "--show-current"]).decode().strip()
    if branch != BRANCH_EXPECTED:
        raise RuntimeError(f"WRONG_BRANCH: {branch}")

    origin = git(["remote", "get-url", "origin"]).decode().strip()
    head = git(["rev-parse", "HEAD"]).decode().strip()
    remote_main = git(["rev-parse", "--verify", "origin/main"]).decode().strip()

    OUT.mkdir(parents=True, exist_ok=True)

    results = []
    patch_parts = []

    for rel in FILES:
        path = PROJECT / rel

        if not path.is_file():
            results.append({
                "path": rel,
                "status": "MISSING",
            })
            continue

        tracked_check = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", rel],
            cwd=PROJECT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        tracked = tracked_check.returncode == 0

        status_raw = git(["status", "--porcelain=v1", "--", rel])
        status = status_raw.decode("utf-8", "replace").strip()

        item = {
            "path": rel,
            "status": "TRACKED" if tracked else "UNTRACKED",
            "git_status": status or "NO_WORKTREE_CHANGE",
            "size": path.stat().st_size,
            "sha256": sha256(path),
        }

        if tracked:
            stat = git([
                "diff", "--no-ext-diff", "--numstat",
                "origin/main", "--", rel
            ]).decode("utf-8", "replace").strip()

            item["diff_vs_origin_main_numstat"] = stat or "NO_DIFF"

            patch = git([
                "diff", "--no-ext-diff", "--no-renames",
                "origin/main", "--", rel
            ]).decode("utf-8", "replace")

            if patch:
                patch_parts.append(
                    f"\n\n===== FILE: {rel} =====\n\n{patch}"
                )
        else:
            item["diff_vs_origin_main_numstat"] = (
                "NEW_FILE_NOT_TRACKED_IN_CURRENT_INDEX"
            )

        results.append(item)

    report = {
        "run_id": RUN_ID,
        "branch": branch,
        "origin": origin,
        "local_head": head,
        "origin_main": remote_main,
        "files_reviewed": len(FILES),
        "backup_files_excluded": [
            "src/core/instrument_identity.py.local-backup",
            "src/data/service.py.local-20261216T083417Z.bak",
        ],
        "results": results,
        "database_opened": False,
        "database_modified": False,
        "master_task_list_modified": False,
        "files_staged": False,
        "commit_created": False,
        "push_executed": False,
    }

    (OUT / "review.json").write_text(
        json.dumps(report, ensure_ascii=True, indent=2),
        encoding="utf-8",
    )

    (OUT / "tracked_diffs.patch").write_text(
        "".join(patch_parts),
        encoding="utf-8",
    )

    lines = [
        "BEHZAD_AI PHONE TO GITHUB CANDIDATE REVIEW",
        f"RUN_ID={RUN_ID}",
        f"BRANCH={branch}",
        f"ORIGIN={origin}",
        f"LOCAL_HEAD={head}",
        f"ORIGIN_MAIN={remote_main}",
        "",
        "FILES:",
    ]

    for item in results:
        lines.append(
            f'{item["status"]} | {item["path"]} | '
            f'{item.get("git_status", "")} | '
            f'{item.get("diff_vs_origin_main_numstat", "")}'
        )

    lines += [
        "",
        f"JSON_REPORT={OUT / 'review.json'}",
        f"DIFF_PATCH={OUT / 'tracked_diffs.patch'}",
        "DATABASE_OPENED=NO",
        "DATABASE_MODIFIED=NO",
        "MASTER_TASK_LIST_MODIFIED=NO",
        "GITHUB_MODIFIED=NO",
        "FILES_STAGED=NO",
        "COMMIT_CREATED=NO",
        "PUSH_EXECUTED=NO",
    ]

    (OUT / "review.txt").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    print("\n===== CANDIDATE REVIEW COMPLETE =====")
    print(f"RUN_ID={RUN_ID}")
    print(f"FILES_REVIEWED={len(FILES)}")
    for item in results:
        print(
            f'{item["status"]}: {item["path"]} | '
            f'{item.get("diff_vs_origin_main_numstat", "")}'
        )

    print(f"REPORT={OUT / 'review.txt'}")
    print(f"JSON={OUT / 'review.json'}")
    print(f"PATCH={OUT / 'tracked_diffs.patch'}")
    print("REVIEW_ONLY=YES")
    print("DATABASE_OPENED=NO")
    print("DATABASE_MODIFIED=NO")
    print("MASTER_TASK_LIST_MODIFIED=NO")
    print("GITHUB_MODIFIED=NO")
    print("FILES_STAGED=NO")
    print("COMMIT_CREATED=NO")
    print("PUSH_EXECUTED=NO")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"REVIEW_STOPPED: {type(exc).__name__}: {exc}")
        print("DATABASE_OPENED=NO")
        print("DATABASE_MODIFIED=NO")
        print("MASTER_TASK_LIST_MODIFIED=NO")
        print("GITHUB_MODIFIED=NO")
        print("FILES_STAGED=NO")
        print("COMMIT_CREATED=NO")
        print("PUSH_EXECUTED=NO")
        sys.exit(2)
