"""Build and verify a source-only BEHZAD_AI release ZIP without runtime data."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile


MANIFEST_NAME = "BEHZAD_AI_PACKAGE_MANIFEST.json"
ALLOWED_DIRS = ("src", "tests", "tools", "docs", "PROJECT_CONTROL", "dashboard", "static", "frontend/src", "frontend/public")
ALLOWED_ROOT_FILES = {
    "README.md", "requirements.txt", "pyproject.toml", "setup.py",
    "pytest.ini", "setup.cfg", "tox.ini", "conftest.py",
    "main.py", "cli.py", "run_all.py", "run_daily_update.py",
    "behzad_STAGE101_FULL.sh",
    "frontend/package.json", "frontend/package-lock.json",
    "frontend/vite.config.ts", "frontend/tsconfig.json", "frontend/index.html",
}
EXCLUDED_PARTS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", "database",
    "data", "logs", "backups", ".update_backups", ".pytest_cache",
}
# Transfer staging may contain encrypted full-project/database snapshots and
# split archive parts. Never include it in a source-only release package.
EXCLUDED_PATH_PREFIXES = ("PROJECT_CONTROL/TRANSFER",)
EXCLUDED_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".wal", ".shm", ".pem", ".key", ".p12", ".pfx", ".zip", ".pyc"}
EXCLUDED_NAMES = {".env", ".env.local", ".env.production", "id_rsa", "id_ed25519"}


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _safe_relative(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError(f"unsafe archive path: {name}")
    return path


def is_allowed(relative):
    path = _safe_relative(relative)
    if any(part in EXCLUDED_PARTS for part in path.parts):
        return False
    if path.name.lower() in EXCLUDED_NAMES:
        return False
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    lowered = path.name.lower()
    if any(token in lowered for token in ("secret", "credential", "private_key", "apikey")):
        return False
    text = path.as_posix()
    if any(text == prefix or text.startswith(prefix + "/") for prefix in EXCLUDED_PATH_PREFIXES):
        return False
    lowered_name = path.name.lower()
    if ".age" in lowered_name or (
        ".part" in lowered_name and lowered_name.rsplit(".part", 1)[-1].isdigit()
    ):
        return False
    return any(text == root or text.startswith(root + "/") for root in ALLOWED_DIRS) or text in ALLOWED_ROOT_FILES


def collect_files(project_root):
    root = Path(project_root).resolve()
    collected = []
    for base in ALLOWED_DIRS:
        folder = root / base
        if not folder.exists():
            continue
        for path in sorted(folder.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            if is_allowed(relative):
                collected.append((relative, path.read_bytes()))
    for name in sorted(ALLOWED_ROOT_FILES):
        path = root / name
        if path.is_file() and not path.is_symlink() and is_allowed(name):
            collected.append((name, path.read_bytes()))
    unique = {}
    for name, data in collected:
        if name in unique:
            raise ValueError(f"duplicate package path: {name}")
        unique[name] = data
    return sorted(unique.items())


def build_source_package(project_root, output_path, *, package_version="0.1.0"):
    root = Path(project_root).resolve()
    output = Path(output_path).expanduser().resolve()
    if output.suffix.lower() != ".zip" or output.is_symlink():
        raise ValueError("output must be a non-symlink .zip path")
    if root == output or root in output.parents and any(
        part in EXCLUDED_PARTS for part in output.relative_to(root).parts
    ):
        raise ValueError("package output cannot be written into a protected project data path")
    files = collect_files(root)
    if not files:
        raise ValueError("no allowed source files were found")
    manifest = {
        "package_name": "BEHZAD_AI",
        "package_version": package_version,
        "package_type": "source_only_no_runtime_data",
        "file_count": len(files),
        "files": [
            {"path": name, "sha256": _sha256(data), "size_bytes": len(data)}
            for name, data in files
        ],
        "master_task_list_sha256": next(
            (_sha256(data) for name, data in files if name == "PROJECT_CONTROL/MASTER_TASK_LIST.md"),
            None,
        ),
        "operational_database_included": False,
        "market_data_included": False,
        "secrets_included": False,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in files:
            archive.writestr(name, data)
        archive.writestr(
            MANIFEST_NAME,
            json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8"),
        )
    verified = verify_source_package(output)
    return {
        "status": "BUILT_AND_VERIFIED",
        "output": str(output),
        "file_count": len(files),
        "package_sha256": _sha256(output.read_bytes()),
        "manifest": manifest,
        "verification": verified,
        "database_opened": False,
        "database_modified": False,
    }


def verify_source_package(package_path):
    with ZipFile(package_path, "r") as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("package contains duplicate archive entries")
        if MANIFEST_NAME not in names:
            raise ValueError("package manifest is missing")
        for name in names:
            _safe_relative(name)
            if name != MANIFEST_NAME and not is_allowed(name):
                raise ValueError(f"forbidden package entry: {name}")
        manifest = json.loads(archive.read(MANIFEST_NAME))
        if manifest.get("package_type") != "source_only_no_runtime_data":
            raise ValueError("package type is not source-only")
        listed = {item["path"]: item for item in manifest.get("files", [])}
        if set(listed) != set(names) - {MANIFEST_NAME}:
            raise ValueError("manifest file set does not match archive")
        for name, item in listed.items():
            data = archive.read(name)
            if len(data) != item["size_bytes"] or _sha256(data) != item["sha256"]:
                raise ValueError(f"package file integrity mismatch: {name}")
        if manifest.get("operational_database_included") is not False:
            raise ValueError("manifest must assert no operational database")
        if manifest.get("market_data_included") is not False:
            raise ValueError("manifest must assert no market data")
        return {
            "status": "PASS",
            "file_count": len(listed),
            "operational_database_included": False,
            "market_data_included": False,
            "manifest_sha256": _sha256(archive.read(MANIFEST_NAME)),
        }


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--version", default="0.1.0")
    args = parser.parse_args()
    result = build_source_package(args.project_root, args.output, package_version=args.version)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
