#!/usr/bin/env python3
"""Safe Termux installer for BEHZAD_AI Package 03."""
from __future__ import annotations
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PAYLOAD = SCRIPT_DIR / "payload"
REQUIRED = [
    Path("src/core/database.py"),
    Path("src/core/config.py"),
    Path("database/schema"),
    Path("database/behzad_ai.sqlite3"),
    Path("tests/test_technical_analysis.py"),
]
TESTS = [
    "tests/test_stage03_registry.py",
    "tests/test_stage03_provenance.py",
]


def locate_root() -> Path:
    candidates = [Path.cwd(), SCRIPT_DIR, Path.home() / "storage/downloads/BEHZAD_AI",
                  Path("/storage/emulated/0/Download/BEHZAD_AI")]
    seen = set()
    for candidate in candidates:
        try:
            candidate = candidate.expanduser().resolve()
        except OSError:
            continue
        if candidate in seen:
            continue
        seen.add(candidate)
        if all((candidate / rel).exists() for rel in REQUIRED):
            return candidate
    raise RuntimeError("Existing BEHZAD_AI project and central database were not found; no changes made")


def backup_database(source: Path, destination: Path) -> None:
    src = sqlite3.connect(str(source))
    dst = sqlite3.connect(str(destination))
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()


def restore_database(source: Path, destination: Path) -> None:
    src = sqlite3.connect(str(source))
    dst = sqlite3.connect(str(destination))
    try:
        dst.execute("PRAGMA foreign_keys=OFF")
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_package() -> None:
    manifest_path = SCRIPT_DIR / "RELEASE_MANIFEST.json"
    if not manifest_path.is_file():
        raise RuntimeError("RELEASE_MANIFEST.json is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_installer = manifest.get("installer_sha256")
    if expected_installer and sha256(Path(__file__).resolve()) != expected_installer:
        raise RuntimeError("Installer checksum mismatch")
    expected_files = manifest.get("payload_sha256", {})
    if not isinstance(expected_files, dict) or not expected_files:
        raise RuntimeError("Release manifest has no valid payload checksum map")
    actual_files = {str(p.relative_to(PAYLOAD)) for p in PAYLOAD.rglob("*") if p.is_file()}
    missing = sorted(set(expected_files) - actual_files)
    if missing:
        raise RuntimeError("Payload files missing from extraction: " + ", ".join(missing))
    # Ignore unlisted stale files left by an earlier ZIP extraction. Only the
    # exact manifest-listed files are ever installed; every listed file must
    # still pass its SHA-256 check.
    if int(manifest.get("payload_file_count", len(expected_files))) != len(expected_files):
        raise RuntimeError("Release manifest payload_file_count is inconsistent")
    for rel, expected in expected_files.items():
        candidate = (PAYLOAD / rel).resolve()
        if PAYLOAD.resolve() not in candidate.parents or not candidate.is_file():
            raise RuntimeError(f"Unsafe or missing manifest payload path: {rel}")
        if sha256(candidate) != expected:
            raise RuntimeError(f"Payload checksum mismatch: {rel}")


def run(command: list[str], root: Path) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(command, cwd=root, env=env, text=True, capture_output=True)


def main() -> int:
    if not PAYLOAD.is_dir():
        raise RuntimeError("Package payload folder is missing; extract the ZIP without excluding payload/")
    verify_package()
    root = locate_root()
    db_path = root / "database/behzad_ai.sqlite3"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = root / "database/backups" / f"pre_package03_{stamp}"
    backup_dir.mkdir(parents=True, exist_ok=False)
    db_backup = backup_dir / "behzad_ai.sqlite3"
    backup_database(db_path, db_backup)

    manifest = json.loads((SCRIPT_DIR / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    files = [PAYLOAD / rel for rel in sorted(manifest["payload_sha256"])]
    if not files:
        raise RuntimeError("Package payload is empty")
    replaced = []
    created = []
    for source in files:
        rel = source.relative_to(PAYLOAD)
        target = (root / rel).resolve()
        if root.resolve() not in target.parents:
            raise RuntimeError(f"Unsafe payload path: {rel}")
        if target.exists():
            saved = backup_dir / rel
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, saved)
            replaced.append(str(rel))
        else:
            created.append(str(rel))

    report_path = root / "PROJECT_CONTROL/PACKAGE_03_INSTALL_REPORT.json"
    try:
        for source in files:
            rel = source.relative_to(PAYLOAD)
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

        missing_tests = [name for name in TESTS if not (root / name).is_file()]
        if missing_tests:
            raise RuntimeError("Installed test files missing: " + ", ".join(missing_tests))

        # Run the complete project suite, not only Stage 03 tests.
        test_run = run([sys.executable, "-m", "pytest", "-q", "--ignore=payload"], root)
        if test_run.returncode != 0:
            raise RuntimeError("Stage 03 tests failed:\n" + test_run.stdout + "\n" + test_run.stderr)

        # No schema migration is required: Stage 03 lineage is embedded in the
        # existing technical_analysis_runs.result_json field.
        migration_data = {"applied_migrations": []}
        health_run = run([sys.executable, "-m", "src.technical_analysis.cli", "health"], root)
        if health_run.returncode != 0:
            raise RuntimeError("Database health verification failed:\n" + health_run.stdout + "\n" + health_run.stderr)
        health_data = json.loads(health_run.stdout)
        if not health_data.get("database", {}).get("ok") or not health_data.get("analysis_table"):
            raise RuntimeError("Database health or Stage 03 analysis table did not pass verification")

        report = {
            "package": "PACKAGE_03_TECHNICAL_ANALYSIS",
            "status": "PASS",
            "installed_at_utc": datetime.now(timezone.utc).isoformat(),
            "project_root": str(root),
            "database_path": str(db_path),
            "database_backup": str(db_backup),
            "migration_count": health_data["database"].get("migration_count"),
            "migrations_applied": migration_data.get("applied_migrations", []),
            "tests": test_run.stdout.strip(),
            "database_health": health_data,
            "created_files": created,
            "replaced_files": replaced,
            "stage_status": "In_progress",
            "real_market_data_acceptance": "Awaiting_source",
        }
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        # The ZIP's staging payload is not part of the project after installation.
        shutil.rmtree(PAYLOAD, ignore_errors=True)
        print("PACKAGE_03_INSTALL: PASS")
        print("TESTS:", test_run.stdout.strip().splitlines()[-1] if test_run.stdout.strip() else "completed")
        print("MIGRATIONS_APPLIED:", json.dumps(migration_data.get("applied_migrations", []), ensure_ascii=False))
        print("DATABASE_INTEGRITY:", health_data["database"].get("integrity"))
        print("DATABASE_BACKUP:", db_backup)
        print("REPORT:", report_path)
        print("STAGE_03_STATUS: IN_PROGRESS (real-source acceptance awaiting final data connection)")
        return 0
    except Exception:
        for rel in reversed(created):
            (root / rel).unlink(missing_ok=True)
        for rel in reversed(replaced):
            saved = backup_dir / rel
            target = root / rel
            if saved.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(saved, target)
        restore_database(db_backup, db_path)
        raise


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PACKAGE_03_INSTALL: FAIL")
        print(type(exc).__name__ + ":", exc)
        raise SystemExit(1)
