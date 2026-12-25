"""Dry-run-first source-only installer with local-difference preservation and rollback."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

try:
    from .package_builder import MANIFEST_NAME, is_allowed, verify_source_package
except ImportError:  # direct Termux script invocation
    from package_builder import MANIFEST_NAME, is_allowed, verify_source_package


MASTER_LIST = "PROJECT_CONTROL/MASTER_TASK_LIST.md"
PROTECTED_PARTS = {"database", "data", "logs", "backups", ".git", ".venv", "node_modules", ".update_backups"}


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _safe_destination(root, relative):
    pure = PurePosixPath(relative)
    if relative == MASTER_LIST:
        raise ValueError("canonical 240-task master list is protected from installation and replacement")
    if pure.is_absolute() or ".." in pure.parts or "\\" in relative:
        raise ValueError(f"unsafe package path: {relative}")
    if not is_allowed(relative) or any(part in PROTECTED_PARTS for part in pure.parts):
        raise ValueError(f"protected or forbidden path: {relative}")
    destination = root.joinpath(*pure.parts)
    resolved_root = root.resolve()
    resolved_destination = destination.resolve(strict=False)
    if resolved_root not in resolved_destination.parents:
        raise ValueError(f"path escapes target root: {relative}")
    if destination.exists() and destination.is_symlink():
        raise ValueError(f"symlink destinations are not allowed: {relative}")
    return destination


def inspect_package(package_path):
    verification = verify_source_package(package_path)
    with ZipFile(package_path, "r") as archive:
        manifest = json.loads(archive.read(MANIFEST_NAME))
    return {
        "status": "VERIFIED",
        "package_path": str(Path(package_path).resolve()),
        "manifest": manifest,
        "verification": verification,
    }


def plan_install(package_path, target_root, *, replace_paths=()):
    package = inspect_package(package_path)
    root = Path(target_root).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise ValueError("target_root must be an existing directory")
    replace_set = set(replace_paths)
    if MASTER_LIST in replace_set:
        raise ValueError("canonical 240-task master list can never be replaced by this installer")
    for item in replace_set:
        _safe_destination(root, item)
    actions = []
    with ZipFile(package_path, "r") as archive:
        for item in package["manifest"]["files"]:
            relative = item["path"]
            if relative == MASTER_LIST:
                actions.append({"path": relative, "action": "PROTECTED_MASTER_LIST", "package_sha256": item["sha256"]})
                continue
            destination = _safe_destination(root, relative)
            if not destination.exists():
                action = "CREATE"
                current_hash = None
            else:
                current_hash = _hash(destination)
                if current_hash == item["sha256"]:
                    action = "SAME"
                elif relative in replace_set:
                    action = "REPLACE_WITH_BACKUP"
                else:
                    action = "PRESERVE_LOCAL_DIFFERENCE"
            actions.append({
                "path": relative,
                "action": action,
                "current_sha256": current_hash,
                "package_sha256": item["sha256"],
                "size_bytes": item["size_bytes"],
            })
    return {
        "status": "DRY_RUN_PLAN",
        "package_path": str(Path(package_path).resolve()),
        "target_root": str(root),
        "actions": actions,
        "create_count": sum(item["action"] == "CREATE" for item in actions),
        "replace_count": sum(item["action"] == "REPLACE_WITH_BACKUP" for item in actions),
        "preserve_count": sum(item["action"] in {"PRESERVE_LOCAL_DIFFERENCE", "PROTECTED_MASTER_LIST"} for item in actions),
        "same_count": sum(item["action"] == "SAME" for item in actions),
        "database_opened": False,
        "database_modified": False,
        "files_modified": False,
    }


def apply_install(plan, *, apply=False):
    if apply is not True:
        raise PermissionError("installation is dry-run only unless apply=True is explicitly supplied")
    if not isinstance(plan, dict) or plan.get("status") != "DRY_RUN_PLAN":
        raise ValueError("a valid dry-run installation plan is required")
    root = Path(plan["target_root"]).resolve()
    package_path = Path(plan["package_path"]).resolve()
    verify_source_package(package_path)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_root = root / ".update_backups" / timestamp
    backup_root.mkdir(parents=True, exist_ok=False)
    installed, skipped, backed_up = [], [], []
    with ZipFile(package_path, "r") as archive:
        for action in plan["actions"]:
            relative = action["path"]
            if action["action"] not in {"CREATE", "REPLACE_WITH_BACKUP"}:
                skipped.append({"path": relative, "action": action["action"]})
                continue
            destination = _safe_destination(root, relative)
            current_hash = _hash(destination) if destination.exists() else None
            if current_hash != action["current_sha256"]:
                skipped.append({"path": relative, "action": "CONCURRENT_LOCAL_CHANGE"})
                continue
            data = archive.read(relative)
            if hashlib.sha256(data).hexdigest() != action["package_sha256"]:
                raise ValueError(f"package changed after planning: {relative}")
            if action["action"] == "REPLACE_WITH_BACKUP":
                backup_path = backup_root / "replaced" / relative
                backup_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(destination, backup_path)
                backed_up.append({
                    "path": relative,
                    "backup_path": str(backup_path.relative_to(root)),
                    "previous_sha256": current_hash,
                })
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
                handle.write(data)
                temporary = Path(handle.name)
            os.replace(temporary, destination)
            installed.append({
                "path": relative,
                "action": action["action"],
                "installed_sha256": action["package_sha256"],
            })
    report = {
        "status": "APPLIED",
        "created_or_replaced": installed,
        "skipped": skipped,
        "backups": backed_up,
        "backup_root": str(backup_root.relative_to(root)),
        "database_opened": False,
        "database_modified": False,
        "master_task_list_modified": False,
    }
    report_path = backup_root / "INSTALL_REPORT.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {**report, "report_path": str(report_path)}


def rollback_install(report_path, *, apply=False):
    if apply is not True:
        raise PermissionError("rollback is dry-run only unless apply=True is explicitly supplied")
    report_file = Path(report_path).resolve()
    report = json.loads(report_file.read_text(encoding="utf-8"))
    root = report_file.parents[2]
    restored, removed, skipped = [], [], []
    backup_root = root / report["backup_root"]
    for item in reversed(report.get("created_or_replaced", [])):
        relative = item["path"]
        if relative == MASTER_LIST:
            skipped.append({"path": relative, "reason": "canonical master list is protected"})
            continue
        destination = _safe_destination(root, relative)
        if not destination.exists() or _hash(destination) != item["installed_sha256"]:
            skipped.append({"path": relative, "reason": "file changed after installation"})
            continue
        if item["action"] == "CREATE":
            destination.unlink()
            removed.append(relative)
        else:
            backup = next((entry for entry in report.get("backups", []) if entry["path"] == relative), None)
            if backup is None:
                skipped.append({"path": relative, "reason": "backup metadata missing"})
                continue
            backup_path = root / backup["backup_path"]
            if not backup_path.is_file() or _hash(backup_path) != backup["previous_sha256"]:
                skipped.append({"path": relative, "reason": "backup integrity check failed"})
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup_path, destination)
            restored.append(relative)
    return {
        "status": "ROLLED_BACK" if not skipped else "PARTIAL_ROLLBACK",
        "restored": restored,
        "removed_created_files": removed,
        "skipped": skipped,
        "database_opened": False,
        "database_modified": False,
        "master_task_list_modified": False,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    plan_parser = sub.add_parser("plan")
    plan_parser.add_argument("--package", required=True)
    plan_parser.add_argument("--target", required=True)
    plan_parser.add_argument("--replace-path", action="append", default=[])
    apply_parser = sub.add_parser("apply")
    apply_parser.add_argument("--plan-json", required=True)
    apply_parser.add_argument("--apply", action="store_true")
    rollback_parser = sub.add_parser("rollback")
    rollback_parser.add_argument("--report", required=True)
    rollback_parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.command == "plan":
        result = plan_install(args.package, args.target, replace_paths=args.replace_path)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    if args.command == "apply":
        plan = json.loads(Path(args.plan_json).read_text(encoding="utf-8"))
        result = apply_install(plan, apply=args.apply)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    result = rollback_install(args.report, apply=args.apply)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
