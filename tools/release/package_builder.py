"""Build and verify bounded, reproducible source-only BEHZAD_AI release ZIPs."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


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
EXCLUDED_PATH_PREFIXES = ("PROJECT_CONTROL/TRANSFER",)
EXCLUDED_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".wal", ".shm", ".pem", ".key", ".p12", ".pfx", ".zip", ".pyc"}
EXCLUDED_NAMES = {".env", ".env.local", ".env.production", "id_rsa", "id_ed25519"}

# Limits are checked from ZIP metadata before any member is decompressed.
MAX_PACKAGE_FILES = 20000
MAX_MANIFEST_BYTES = 8 * 1024 * 1024
MAX_SINGLE_FILE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_UNCOMPRESSED_BYTES = 512 * 1024 * 1024
MAX_COMPRESSION_RATIO = 1000


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _safe_relative(name):
    if not isinstance(name, str) or not name or "\x00" in name:
        raise ValueError(f"unsafe archive path: {name!r}")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError(f"unsafe archive path: {name}")
    if path.as_posix() != name or name.endswith("/"):
        raise ValueError(f"non-canonical archive path: {name}")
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
    total_bytes = 0

    def add(path, relative):
        nonlocal total_bytes
        if path.is_symlink() or not path.is_file() or not is_allowed(relative):
            return
        size = path.stat().st_size
        if size > MAX_SINGLE_FILE_BYTES:
            raise ValueError(f"source file exceeds package size limit: {relative}")
        total_bytes += size
        if total_bytes > MAX_TOTAL_UNCOMPRESSED_BYTES:
            raise ValueError("source package exceeds total uncompressed size limit")
        collected.append((relative, path.read_bytes()))

    for base in ALLOWED_DIRS:
        folder = root / base
        if not folder.exists():
            continue
        for path in sorted(folder.rglob("*")):
            relative = path.relative_to(root).as_posix()
            add(path, relative)
    for name in sorted(ALLOWED_ROOT_FILES):
        add(root / name, name)

    unique = {}
    folded = set()
    for name, data in collected:
        if name in unique:
            raise ValueError(f"duplicate package path: {name}")
        folded_name = name.casefold()
        if folded_name in folded:
            raise ValueError(f"case-insensitive package path collision: {name}")
        folded.add(folded_name)
        unique[name] = data
    if len(unique) > MAX_PACKAGE_FILES:
        raise ValueError("source package exceeds file-count limit")
    return sorted(unique.items())


def _manifest_for(files, package_version):
    return {
        "manifest_schema_version": 1,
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


def _write_deterministic_member(archive, name, data):
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o644) << 16
    info.flag_bits = 0
    archive.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)


def build_source_package(project_root, output_path, *, package_version="0.1.0"):
    if not isinstance(package_version, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,63}", package_version):
        raise ValueError("package_version must be a non-empty safe version token")
    root = Path(project_root).resolve()
    output_candidate = Path(output_path).expanduser()
    if output_candidate.is_symlink():
        raise ValueError("output must be a non-symlink .zip path")
    output = output_candidate.resolve()
    if output.suffix.lower() != ".zip":
        raise ValueError("output must be a non-symlink .zip path")
    if root == output or root in output.parents and any(
        part in EXCLUDED_PARTS for part in output.relative_to(root).parts
    ):
        raise ValueError("package output cannot be written into a protected project data path")
    files = collect_files(root)
    if not files:
        raise ValueError("no allowed source files were found")
    manifest = _manifest_for(files, package_version)
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in files:
            _write_deterministic_member(archive, name, data)
        manifest_bytes = json.dumps(
            manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")
        _write_deterministic_member(archive, MANIFEST_NAME, manifest_bytes)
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


def _validate_archive_metadata(infos):
    if len(infos) > MAX_PACKAGE_FILES + 1:
        raise ValueError("package exceeds archive entry-count limit")
    names = [item.filename for item in infos]
    if len(names) != len(set(names)):
        raise ValueError("package contains duplicate archive entries")
    folded = set()
    total = 0
    for info in infos:
        if info.is_dir():
            raise ValueError(f"directory entries are not permitted: {info.filename}")
        _safe_relative(info.filename)
        folded_name = info.filename.casefold()
        if folded_name in folded:
            raise ValueError(f"case-insensitive archive path collision: {info.filename}")
        folded.add(folded_name)
        mode = (info.external_attr >> 16) & 0xFFFF
        kind = stat.S_IFMT(mode)
        if kind == stat.S_IFLNK or kind not in {0, stat.S_IFREG, stat.S_IFDIR}:
            raise ValueError(f"non-regular archive member is forbidden: {info.filename}")
        if info.flag_bits & 0x1:
            raise ValueError("encrypted archive members are not supported")
        limit = MAX_MANIFEST_BYTES if info.filename == MANIFEST_NAME else MAX_SINGLE_FILE_BYTES
        if info.file_size < 0 or info.file_size > limit:
            raise ValueError(f"archive member exceeds size limit: {info.filename}")
        total += info.file_size
        if total > MAX_TOTAL_UNCOMPRESSED_BYTES + MAX_MANIFEST_BYTES:
            raise ValueError("package exceeds total uncompressed size limit")
        if info.file_size and info.compress_size == 0:
            raise ValueError(f"invalid compressed size for archive member: {info.filename}")
        if info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO:
            raise ValueError(f"archive compression ratio exceeds safety limit: {info.filename}")
    if MANIFEST_NAME not in names:
        raise ValueError("package manifest is missing")
    return names


def _validate_manifest(manifest, archive_names):
    if not isinstance(manifest, dict):
        raise ValueError("package manifest must be an object")
    if type(manifest.get("manifest_schema_version")) is not int or manifest["manifest_schema_version"] != 1:
        raise ValueError("unsupported package manifest schema")
    if manifest.get("package_name") != "BEHZAD_AI":
        raise ValueError("unexpected package name")
    version = manifest.get("package_version")
    if not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,63}", version):
        raise ValueError("invalid package version in manifest")
    if manifest.get("package_type") != "source_only_no_runtime_data":
        raise ValueError("package type is not source-only")
    entries = manifest.get("files")
    if not isinstance(entries, list) or len(entries) > MAX_PACKAGE_FILES:
        raise ValueError("manifest files must be a bounded list")
    if type(manifest.get("file_count")) is not int or manifest["file_count"] != len(entries):
        raise ValueError("manifest file_count does not match files list")
    listed = {}
    folded = set()
    for index, item in enumerate(entries):
        if not isinstance(item, dict):
            raise ValueError(f"manifest files[{index}] must be an object")
        name, digest, size = item.get("path"), item.get("sha256"), item.get("size_bytes")
        _safe_relative(name)
        if not is_allowed(name):
            raise ValueError(f"forbidden package entry: {name}")
        if name in listed or name.casefold() in folded:
            raise ValueError(f"duplicate manifest path: {name}")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"invalid SHA-256 for manifest path: {name}")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0 or size > MAX_SINGLE_FILE_BYTES:
            raise ValueError(f"invalid size for manifest path: {name}")
        listed[name] = item
        folded.add(name.casefold())
    if set(listed) != set(archive_names) - {MANIFEST_NAME}:
        raise ValueError("manifest file set does not match archive")
    if manifest.get("operational_database_included") is not False:
        raise ValueError("manifest must assert no operational database")
    if manifest.get("market_data_included") is not False:
        raise ValueError("manifest must assert no market data")
    if manifest.get("secrets_included") is not False:
        raise ValueError("manifest must assert no secrets")
    master_hash = next(
        (item["sha256"] for name, item in listed.items() if name == "PROJECT_CONTROL/MASTER_TASK_LIST.md"),
        None,
    )
    if manifest.get("master_task_list_sha256") != master_hash:
        raise ValueError("master task list manifest hash mismatch")
    return listed


def verify_source_package(package_path):
    with ZipFile(package_path, "r") as archive:
        names = _validate_archive_metadata(archive.infolist())
        manifest_bytes = archive.read(MANIFEST_NAME)
        try:
            manifest = json.loads(manifest_bytes)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("package manifest is not valid UTF-8 JSON") from exc
        listed = _validate_manifest(manifest, names)
        for name, item in listed.items():
            data = archive.read(name)
            if len(data) != item["size_bytes"] or _sha256(data) != item["sha256"]:
                raise ValueError(f"package file integrity mismatch: {name}")
        return {
            "status": "PASS",
            "file_count": len(listed),
            "operational_database_included": False,
            "market_data_included": False,
            "secrets_included": False,
            "manifest_sha256": _sha256(manifest_bytes),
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
