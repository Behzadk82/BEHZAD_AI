#!/usr/bin/env python3
"""DB-01 read-only SQLite inventory. Never creates, alters, or migrates the database."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def inspect_database(database_path: str | Path, schema_dir: str | Path | None = None) -> dict[str, Any]:
    path = Path(database_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {path}")

    uri = path.as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA query_only = ON")
        integrity_rows = [row[0] for row in conn.execute("PRAGMA quick_check").fetchall()]
        fk_violations = [dict(row) for row in conn.execute("PRAGMA foreign_key_check").fetchall()]
        objects = conn.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master "
            "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
        ).fetchall()

        tables: list[dict[str, Any]] = []
        views: list[dict[str, Any]] = []
        total_rows = 0
        for obj in objects:
            kind, name = obj["type"], obj["name"]
            if kind == "view":
                views.append({"name": name, "sql": obj["sql"]})
                continue
            if kind != "table":
                continue

            qname = _quote_identifier(name)
            count = int(conn.execute(f"SELECT COUNT(*) FROM {qname}").fetchone()[0])
            total_rows += count
            columns = []
            for col in conn.execute(f"PRAGMA table_info({qname})").fetchall():
                columns.append({
                    "cid": col["cid"], "name": col["name"], "type": col["type"],
                    "not_null": bool(col["notnull"]), "default": col["dflt_value"],
                    "primary_key_position": col["pk"],
                })

            foreign_keys = [dict(row) for row in conn.execute(f"PRAGMA foreign_key_list({qname})")]
            indexes = []
            for idx in conn.execute(f"PRAGMA index_list({qname})").fetchall():
                idx_name = idx["name"]
                index_columns = [
                    dict(row) for row in conn.execute(
                        f"PRAGMA index_info({_quote_identifier(idx_name)})"
                    ).fetchall()
                ]
                indexes.append({
                    "name": idx_name, "unique": bool(idx["unique"]),
                    "origin": idx["origin"], "partial": bool(idx["partial"]),
                    "columns": index_columns,
                })

            tables.append({
                "name": name, "row_count": count,
                "empty": count == 0, "columns": columns,
                "column_count": len(columns), "foreign_keys": foreign_keys,
                "indexes": indexes, "create_sql": obj["sql"],
            })

        migration_ledger = []
        migration_table_exists = any(t["name"] == "schema_migrations" for t in tables)
        if migration_table_exists:
            migration_ledger = [
                dict(row) for row in conn.execute(
                    "SELECT version, checksum, applied_at FROM schema_migrations ORDER BY version"
                ).fetchall()
            ]

        migration_files = []
        if schema_dir:
            directory = Path(schema_dir).expanduser().resolve()
            if directory.is_dir():
                migration_files = sorted(p.name for p in directory.glob("*.sql"))

        applied = {row["version"] for row in migration_ledger}
        return {
            "report_type": "DB-01_READ_ONLY_SQLITE_INVENTORY",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "database": {
                "path": str(path), "size_bytes": path.stat().st_size,
                "sqlite_version": sqlite3.sqlite_version,
                "journal_mode": conn.execute("PRAGMA journal_mode").fetchone()[0],
                "foreign_keys_setting": conn.execute("PRAGMA foreign_keys").fetchone()[0],
            },
            "integrity": {
                "quick_check": integrity_rows,
                "quick_check_ok": integrity_rows == ["ok"],
                "foreign_key_violation_count": len(fk_violations),
                "foreign_key_violations": fk_violations,
            },
            "summary": {
                "table_count": len(tables), "view_count": len(views),
                "total_rows": total_rows,
                "empty_table_count": sum(1 for t in tables if t["empty"]),
                "tables_without_primary_key": [
                    t["name"] for t in tables
                    if not any(c["primary_key_position"] for c in t["columns"])
                ],
                "tables_without_indexes": [t["name"] for t in tables if not t["indexes"]],
            },
            "tables": tables,
            "views": views,
            "migrations": {
                "ledger_exists": migration_table_exists,
                "applied": migration_ledger,
                "files_found": migration_files,
                "files_not_applied": sorted(set(migration_files) - applied),
                "applied_files_missing": sorted(applied - set(migration_files)) if migration_files else [],
            },
            "safety": {
                "database_open_mode": "read-only",
                "query_only": True,
                "schema_changed": False,
                "migration_executed": False,
                "database_rows_modified": False,
            },
        }
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="database/behzad_ai.sqlite3", help="SQLite database path")
    parser.add_argument("--schema-dir", default="database/schema", help="SQL migration directory")
    parser.add_argument(
        "--output", default="PROJECT_CONTROL/reports/DB01_READ_ONLY_INVENTORY.json",
        help="JSON report output path",
    )
    args = parser.parse_args()

    try:
        report = inspect_database(args.db, args.schema_dir)
    except (OSError, sqlite3.Error) as exc:
        print(f"DB01_READ_ONLY_FAILED: {exc}", file=sys.stderr)
        return 2

    output = Path(args.output).expanduser()
    if not output.is_absolute():
        output = Path.cwd() / output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "PASS",
        "database": report["database"],
        "summary": report["summary"],
        "integrity": report["integrity"],
        "report": str(output.resolve()),
        "safety": report["safety"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
