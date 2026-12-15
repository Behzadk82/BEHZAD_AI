#!/usr/bin/env python3
"""Safe installer for BEHZAD_AI Package 06 (macroeconomics/intermarket)."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PAYLOAD = ROOT / "PACKAGE_06_PAYLOAD"
DB_PATH = ROOT / "database" / "behzad_ai.sqlite3"
MIGRATION = "0013_macro_economic_data.sql"
TEST_COMPAT_FILES = (
    "tests/test_core.py",
    "tests/test_data.py",
    "tests/test_indicators.py",
    "tests/test_indicators_advanced.py",
)


def now_stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def backup_database(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(source))
    dst = sqlite3.connect(str(destination))
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()


def database_checks(path):
    conn = sqlite3.connect(str(path))
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        foreign = conn.execute("PRAGMA foreign_key_check").fetchall()
        migrations = []
        if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
        ).fetchone():
            migrations = [row[0] for row in conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            )]
        return integrity, foreign, migrations
    finally:
        conn.close()


def write_backup_file(source, backup_root, relative):
    backup_path = backup_root / "project_files" / relative
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, backup_path)


def patch_legacy_migration_expectations(root, backup_root, touched):
    core = root / "tests" / "test_core.py"
    if core.exists():
        original = core.read_text(encoding="utf-8")
        updated = re.sub(
            r'("0012_codal_document_identity_linkage\.sql"\s*)\]',
            r'\1, "0013_macro_economic_data.sql"]',
            original,
        )
        if updated != original:
            write_backup_file(core, backup_root, Path("tests/test_core.py"))
            touched.add(Path("tests/test_core.py"))
            core.write_text(updated, encoding="utf-8", newline="")

    for relative in TEST_COMPAT_FILES:
        path = root / relative
        if not path.exists():
            continue
        original = path.read_text(encoding="utf-8")
        updated = re.sub(
            r'(migration_count["\']?\]\s*,\s*)12\b',
            r'\g<1>13',
            original,
        )
        if updated != original:
            write_backup_file(path, backup_root, Path(relative))
            touched.add(Path(relative))
            path.write_text(updated, encoding="utf-8", newline="")


def rollback(root, backup_root, touched, newly_created, database_backup):
    for relative in sorted(touched, key=lambda x: len(x.parts), reverse=True):
        saved = backup_root / "project_files" / relative
        target = root / relative
        if saved.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(saved, target)
    for relative in sorted(newly_created, key=lambda x: len(x.parts), reverse=True):
        target = root / relative
        if target.is_file():
            target.unlink()
    if database_backup and database_backup.exists():
        backup_database(database_backup, DB_PATH)


def main():
    report = {
        "package": "PACKAGE_06_MACROECONOMICS",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "status": "FAILED",
        "stage_status": "In_progress",
        "source_acceptance": "Awaiting_source",
    }
    if not (ROOT / "src" / "core" / "database.py").exists():
        raise SystemExit("ERROR: run this installer from the BEHZAD_AI project root.")
    if not DB_PATH.exists():
        raise SystemExit(f"ERROR: central SQLite database not found: {DB_PATH}")
    manifest_path = PAYLOAD / "PACKAGE_06_MANIFEST.json"
    if not manifest_path.exists():
        raise SystemExit("ERROR: PACKAGE_06_PAYLOAD/PACKAGE_06_MANIFEST.json is missing.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files", [])
    if not files:
        raise SystemExit("ERROR: package manifest contains no files.")
    for item in files:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise SystemExit(f"ERROR: unsafe manifest path: {relative}")
        source = PAYLOAD / relative
        if not source.is_file() or sha256(source) != item["sha256"]:
            raise SystemExit(f"ERROR: payload checksum mismatch: {relative}")

    integrity, foreign, migrations = database_checks(DB_PATH)
    if integrity != "ok" or foreign:
        raise SystemExit(
            f"ERROR: central database pre-check failed: integrity={integrity}, "
            f"foreign_key_violations={len(foreign)}"
        )

    stamp = now_stamp()
    backup_root = ROOT / "database" / "backups" / f"pre_package06_{stamp}"
    backup_root.mkdir(parents=True, exist_ok=False)
    database_backup = backup_root / "behzad_ai_before_package06.sqlite3"
    backup_database(DB_PATH, database_backup)
    report["database_backup"] = str(database_backup)
    report["pre_migration_count"] = len(migrations)

    touched = set()
    newly_created = set()
    try:
        for item in files:
            relative = Path(item["path"])
            source = PAYLOAD / relative
            target = ROOT / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                write_backup_file(target, backup_root, relative)
                touched.add(relative)
            else:
                newly_created.add(relative)
            shutil.copy2(source, target)

        patch_legacy_migration_expectations(ROOT, backup_root, touched)

        sys.path.insert(0, str(ROOT))
        from src.core.database import Database
        applied = Database(DB_PATH).initialize(ROOT / "database" / "schema")
        integrity, foreign, migrations = database_checks(DB_PATH)
        if integrity != "ok" or foreign:
            raise RuntimeError(
                f"post-migration database check failed: integrity={integrity}, "
                f"foreign_key_violations={len(foreign)}"
            )
        if MIGRATION not in migrations:
            raise RuntimeError(f"migration was not recorded: {MIGRATION}")

        test = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=ROOT, capture_output=True, text=True, timeout=900,
        )
        report["pytest_exit_code"] = test.returncode
        report["pytest_output"] = (test.stdout + "\n" + test.stderr)[-30000:]
        if test.returncode != 0:
            raise RuntimeError("full pytest suite failed")

        integrity, foreign, migrations = database_checks(DB_PATH)
        report.update({
            "status": "PASS",
            "installer_result": "PACKAGE_06_INSTALL: PASS",
            "migrations_applied": applied,
            "migration_count": len(migrations),
            "database_integrity": integrity,
            "foreign_key_violations": len(foreign),
            "pytest_summary": next(
                (line.strip() for line in (test.stdout + test.stderr).splitlines()
                 if re.search(r"\d+ passed", line)),
                "pytest completed; summary not parsed",
            ),
            "source_acceptance": "Awaiting_source",
            "stage_status": "In_progress",
            "finished_at": datetime.now(timezone.utc).isoformat(),
        })
    except Exception as exc:
        rollback(ROOT, backup_root, touched, newly_created, database_backup)
        report["error"] = str(exc)
        report["rollback"] = "completed"
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        report_path = ROOT / "PROJECT_CONTROL" / "PACKAGE_06_INSTALL_REPORT.json"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("PACKAGE_06_INSTALL: FAIL")
        print("ROLLBACK: COMPLETED")
        print("ERROR:", exc)
        print("REPORT:", report_path)
        raise SystemExit(1)

    report_path = ROOT / "PROJECT_CONTROL" / "PACKAGE_06_INSTALL_REPORT.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PACKAGE_06_INSTALL: PASS")
    print("DATABASE_BACKUP:", database_backup)
    print("MIGRATIONS_APPLIED:", applied)
    print("MIGRATION_COUNT:", len(migrations))
    print("DATABASE_INTEGRITY:", integrity)
    print("FOREIGN_KEY_VIOLATIONS:", len(foreign))
    print("TESTS:", report["pytest_summary"])
    print("SOURCE_ACCEPTANCE: AWAITING_SOURCE")
    print("STAGE_06_STATUS: IN_PROGRESS")
    print("REPORT:", report_path)


if __name__ == "__main__":
    main()
