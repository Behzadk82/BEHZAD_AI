"""Command-line interface for setup and operational checks."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from .config import load_settings
from .database import Database, DatabaseError
from .orchestrator import Orchestrator

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="behzad-ai", description="BEHZAD_AI core")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="Create the central database and apply migrations")
    sub.add_parser("health", help="Check central database and core health")
    sub.add_parser("backup", help="Create a consistent SQLite backup")
    sub.add_parser("show-config", help="Show effective non-secret configuration")
    return parser

def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = load_settings()
    db = Database(settings.database_path, settings.busy_timeout_ms)
    migrations = settings.project_root / "database" / "schema"
    try:
        if args.command == "init-db":
            applied = db.initialize(migrations)
            print(json.dumps({"database": str(db.path), "applied_migrations": applied,
                              "status": "initialized"}, ensure_ascii=False, indent=2))
            return 0
        if args.command == "health":
            report = Orchestrator(db).health_report()
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["ok"] else 2
        if args.command == "backup":
            path = db.backup(settings.backup_dir)
            print(f"Backup created: {path}")
            return 0
        if args.command == "show-config":
            print(json.dumps({
                "project_root": str(settings.project_root),
                "database_path": str(settings.database_path),
                "backup_dir": str(settings.backup_dir),
                "log_level": settings.log_level,
                "busy_timeout_ms": settings.busy_timeout_ms,
            }, ensure_ascii=False, indent=2))
            return 0
    except (DatabaseError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1
    return 2
