#!/usr/bin/env python3
"""Robust Termux installer for BEHZAD_AI stage 12."""
from pathlib import Path
import importlib
import json
import shutil
import sqlite3
import sys
import traceback

PACKAGE_DIR = Path(__file__).resolve().parent

def find_project_root():
    candidates = [Path.cwd().resolve(), PACKAGE_DIR.parent.resolve()]
    for start in list(candidates):
        candidates.extend(start.parents)
    seen = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        if (candidate / "src" / "core" / "database.py").is_file() and (candidate / "database").is_dir():
            return candidate
    raise SystemExit(
        "PROJECT_ROOT_NOT_FOUND: اجرا را از پوشه اصلی BEHZAD_AI انجام دهید؛ "
        "مسیر مورد انتظار شامل src/core/database.py و database/ است. "
        f"cwd={Path.cwd().resolve()} | installer={PACKAGE_DIR}"
    )

PROJECT = find_project_root()
# Both paths are needed for namespace-package layouts and Termux launch modes.
for entry in (str(PROJECT), str(PROJECT / "src")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

control = PROJECT / "PROJECT_CONTROL"
backup = control / "backups" / "pre_stage12_package_install"
backup.mkdir(parents=True, exist_ok=True)
db = PROJECT / "database" / "behzad_ai.sqlite3"
backup_file = None

# SQLite online backup avoids importing project code before payload installation.
if db.exists():
    backup_file = backup / f"behzad_ai_pre_stage12.sqlite3"
    source_conn = sqlite3.connect(str(db))
    target_conn = sqlite3.connect(str(backup_file))
    try:
        source_conn.backup(target_conn)
    finally:
        target_conn.close()
        source_conn.close()

payload = PACKAGE_DIR / "payload"
if not payload.is_dir():
    raise SystemExit(f"PACKAGE_PAYLOAD_MISSING: {payload}")
for source in sorted(payload.rglob("*")):
    if not source.is_file() or "__pycache__" in source.parts or source.suffix == ".pyc":
        continue
    relative = source.relative_to(payload)
    destination = PROJECT / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and relative.parts[0] == "src":
        saved = backup / (str(relative).replace("/", "__") + ".bak")
        shutil.copy2(destination, saved)
    shutil.copy2(source, destination)

try:
    database_module = importlib.import_module("src.core.database")
except Exception as exc:
    raise SystemExit(
        "CORE_DATABASE_IMPORT_FAILED: " + repr(exc) + " | "
        f"project={PROJECT} | src_exists={(PROJECT / 'src').is_dir()} | "
        f"core_file={(PROJECT / 'src' / 'core' / 'database.py').is_file()} | "
        f"sys_path={sys.path[:5]}"
    )
Database = getattr(database_module, "Database", None)
if Database is None:
    raise SystemExit("CORE_DATABASE_CONTRACT_FAILED: src.core.database.Database یافت نشد")

database = Database(db)
applied = database.initialize(PROJECT / "database" / "schema")
health = database.health_check()
if not isinstance(health, dict) or not health.get("ok"):
    raise SystemExit("DATABASE_HEALTH_FAILED: " + json.dumps(health, ensure_ascii=False, default=str))

report = {
    "package": "12",
    "project_root": str(PROJECT),
    "backup_directory": str(backup),
    "database_backup": str(backup_file) if backup_file else None,
    "migrations_applied": applied,
    "database_health": health,
    "operational_acceptance": "AWAITING_SOURCE",
    "stage_status": "IN_PROGRESS",
}
report_path = control / "STAGE12_INSTALL_REPORT.json"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
