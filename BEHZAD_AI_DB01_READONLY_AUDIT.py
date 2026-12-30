#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BEHZAD_AI DB-01 READ-ONLY DATABASE AUDIT
- Does not modify the project or database.
- Opens SQLite in read-only mode and enables query_only.
- Produces JSON, CSV and TXT reports in a new output directory.
Python 3.9+
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

DEFAULT_PROJECT = Path("/storage/emulated/0/Download/BEHZAD_AI")
DEFAULT_DB_RELATIVE = Path("database/behzad_ai.sqlite3")

def sha256_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()

def qident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'

def open_readonly(path: Path) -> sqlite3.Connection:
    uri = path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=60)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    conn.execute("PRAGMA busy_timeout=60000")
    return conn

def json_dump(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only DB-01 audit for BEHZAD_AI SQLite.")
    ap.add_argument("--project", default=str(DEFAULT_PROJECT), help="Project root")
    ap.add_argument("--db", default="", help="Exact SQLite database path; overrides default")
    ap.add_argument("--output", default="", help="Output parent directory")
    args = ap.parse_args()

    project = Path(args.project).expanduser()
    if not project.is_dir():
        print(f"ERROR: project directory not found: {project}")
        return 2

    db_path = Path(args.db).expanduser() if args.db else project / DEFAULT_DB_RELATIVE
    if not db_path.is_file():
        print(f"ERROR: expected central DB not found: {db_path}")
        print("No automatic database substitution was made. Re-run with --db and the exact verified DB path.")
        return 3

    stamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    out_parent = Path(args.output).expanduser() if args.output else project.parent
    out_dir = out_parent / f"BEHZAD_AI_DB01_READONLY_AUDIT_{stamp}"
    out_dir.mkdir(parents=True, exist_ok=False)

    result = {
        "audit_type": "READ_ONLY",
        "project_root": str(project.resolve()),
        "database": str(db_path.resolve()),
        "started_at": datetime.now().astimezone().isoformat(),
        "database_size_bytes": db_path.stat().st_size,
        "database_sha256_before": sha256_file(db_path),
        "sqlite_version": sqlite3.sqlite_version,
        "tables": [],
        "views": [],
        "triggers": [],
        "errors": [],
        "safety": {
            "sqlite_uri_mode": "ro",
            "pragma_query_only": True,
            "schema_changes": False,
            "data_changes": False,
            "migrations": False,
            "backup_or_restore": False
        }
    }

    try:
        conn = open_readonly(db_path)
        try:
            result["journal_mode"] = conn.execute("PRAGMA journal_mode").fetchone()[0]
            result["foreign_keys_pragma"] = conn.execute("PRAGMA foreign_keys").fetchone()[0]
            result["page_count"] = conn.execute("PRAGMA page_count").fetchone()[0]
            result["page_size"] = conn.execute("PRAGMA page_size").fetchone()[0]
            result["freelist_count"] = conn.execute("PRAGMA freelist_count").fetchone()[0]

            objects = conn.execute("""
                SELECT type, name, tbl_name, sql
                FROM sqlite_master
                WHERE name NOT LIKE 'sqlite_%'
                ORDER BY type, name
            """).fetchall()

            tables = [r for r in objects if r["type"] == "table"]
            result["views"] = [{"name": r["name"], "sql": r["sql"]} for r in objects if r["type"] == "view"]
            result["triggers"] = [{"name": r["name"], "table": r["tbl_name"], "sql": r["sql"]}
                                  for r in objects if r["type"] == "trigger"]
            result["object_counts"] = {
                "tables": len(tables),
                "views": len(result["views"]),
                "triggers": len(result["triggers"]),
                "indexes": sum(1 for r in objects if r["type"] == "index")
            }

            for table_row in tables:
                name = table_row["name"]
                table = {"name": name, "sql": table_row["sql"], "columns": [], "foreign_keys": [],
                         "indexes": [], "row_count": None, "count_status": "PENDING"}
                try:
                    table["row_count"] = conn.execute(
                        f"SELECT COUNT(*) FROM {qident(name)}"
                    ).fetchone()[0]
                    table["count_status"] = "OK"
                except Exception as e:
                    table["count_status"] = "ERROR"
                    table["count_error"] = str(e)

                for c in conn.execute(f"PRAGMA table_info({qident(name)})").fetchall():
                    table["columns"].append({
                        "cid": c["cid"], "name": c["name"], "type": c["type"],
                        "notnull": c["notnull"], "default": c["dflt_value"], "pk_position": c["pk"]
                    })

                for fk in conn.execute(f"PRAGMA foreign_key_list({qident(name)})").fetchall():
                    table["foreign_keys"].append({
                        "id": fk["id"], "seq": fk["seq"], "referenced_table": fk["table"],
                        "from_column": fk["from"], "to_column": fk["to"],
                        "on_update": fk["on_update"], "on_delete": fk["on_delete"],
                        "match": fk["match"]
                    })

                for ix in conn.execute(f"PRAGMA index_list({qident(name)})").fetchall():
                    ix_name = ix["name"]
                    ix_info = conn.execute(f"PRAGMA index_info({qident(ix_name)})").fetchall()
                    table["indexes"].append({
                        "name": ix_name, "unique": ix["unique"], "origin": ix["origin"],
                        "partial": ix["partial"],
                        "columns": [x["name"] for x in ix_info]
                    })
                result["tables"].append(table)

            # Structural and referential integrity checks; read-only.
            try:
                result["integrity_check"] = [r[0] for r in conn.execute("PRAGMA integrity_check").fetchall()]
            except Exception as e:
                result["integrity_check_error"] = str(e)
            try:
                fk_rows = conn.execute("PRAGMA foreign_key_check").fetchall()
                result["foreign_key_check"] = [dict(r) for r in fk_rows[:10000]]
                result["foreign_key_violation_count_returned"] = len(fk_rows)
            except Exception as e:
                result["foreign_key_check_error"] = str(e)

            # Data coverage heuristics: names only; not a claim that data is valid.
            patterns = {
                "instrument_identity": ["instrument", "symbol", "company", "issuer", "identity"],
                "market_quotes": ["quote", "market_watch", "market_data", "price", "trade", "ohlc"],
                "history": ["history", "daily", "bar", "candle", "index_history"],
                "raw_ingestion": ["raw", "payload", "batch", "ingestion", "source", "fetch", "request"],
                "ownership": ["shareholder", "ownership", "real", "legal", "investor"],
                "codal_documents": ["codal", "disclosure", "document", "announcement"],
                "financials": ["financial", "balance", "income", "cash_flow", "statement"],
                "events": ["event", "capital_increase", "dividend", "assembly"],
                "news": ["news", "sentiment", "article"],
                "derivatives_microstructure": ["option", "future", "order_book", "depth", "timesales", "footprint"]
            }
            table_names = [t["name"] for t in result["tables"]]
            result["table_name_coverage_hints"] = {
                group: [n for n in table_names if any(p in n.lower() for p in terms)]
                for group, terms in patterns.items()
            }
            result["empty_tables"] = [t["name"] for t in result["tables"]
                                      if t["count_status"] == "OK" and t["row_count"] == 0]
            result["count_errors"] = [t["name"] for t in result["tables"] if t["count_status"] != "OK"]
            result["total_rows_sum_of_table_counts"] = sum(
                t["row_count"] for t in result["tables"] if isinstance(t["row_count"], int)
            )
        finally:
            conn.close()
    except Exception as e:
        result["errors"].append(repr(e))
        json_dump(out_dir / "DB01_AUDIT.json", result)
        print(f"ERROR: audit failed: {e}")
        print(f"Partial report: {out_dir}")
        return 4

    result["finished_at"] = datetime.now().astimezone().isoformat()
    result["database_sha256_after"] = sha256_file(db_path)
    result["database_hash_unchanged"] = (
        result["database_sha256_before"] == result["database_sha256_after"]
    )

    json_dump(out_dir / "DB01_AUDIT.json", result)

    with (out_dir / "TABLE_INVENTORY.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["table", "row_count", "count_status", "column_count", "foreign_key_count", "index_count"])
        for t in result["tables"]:
            w.writerow([t["name"], t["row_count"], t["count_status"], len(t["columns"]),
                        len(t["foreign_keys"]), len(t["indexes"])])

    with (out_dir / "COLUMN_INVENTORY.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["table", "column", "type", "not_null", "default", "pk_position"])
        for t in result["tables"]:
            for c in t["columns"]:
                w.writerow([t["name"], c["name"], c["type"], c["notnull"], c["default"], c["pk_position"]])

    with (out_dir / "DB01_AUDIT_SUMMARY.txt").open("w", encoding="utf-8") as f:
        f.write("BEHZAD_AI DB-01 READ-ONLY AUDIT\n")
        f.write("=" * 72 + "\n")
        f.write(f"Project: {result['project_root']}\nDatabase: {result['database']}\n")
        f.write(f"Size bytes: {result['database_size_bytes']}\n")
        f.write(f"SHA256 before: {result['database_sha256_before']}\n")
        f.write(f"SHA256 after:  {result['database_sha256_after']}\n")
        f.write(f"Hash unchanged: {result['database_hash_unchanged']}\n")
        f.write(f"Tables: {result['object_counts']['tables']}\n")
        f.write(f"Views: {result['object_counts']['views']}\n")
        f.write(f"Triggers: {result['object_counts']['triggers']}\n")
        f.write(f"Indexes: {result['object_counts']['indexes']}\n")
        f.write(f"Sum of table row counts: {result['total_rows_sum_of_table_counts']}\n")
        f.write(f"Empty tables: {len(result['empty_tables'])}\n")
        f.write(f"Count errors: {len(result['count_errors'])}\n")
        f.write(f"Integrity check: {result.get('integrity_check', result.get('integrity_check_error'))}\n")
        f.write(f"Foreign key violations returned: {result.get('foreign_key_violation_count_returned', 'unknown')}\n")
        f.write("\nEMPTY TABLES\n")
        for n in result["empty_tables"]:
            f.write(f"- {n}\n")
        f.write("\nTABLE NAME COVERAGE HINTS (heuristic only)\n")
        for group, names in result["table_name_coverage_hints"].items():
            f.write(f"{group}: {', '.join(names) if names else '(no matching table name)'}\n")
        f.write("\nSAFETY\nNo schema/data writes, migration, backup, restore, install or source changes.\n")

    print("DB01_READONLY_AUDIT: PASS")
    print(f"REPORT_DIR={out_dir}")
    print(f"TABLES={result['object_counts']['tables']} ROWS_SUM={result['total_rows_sum_of_table_counts']}")
    print(f"EMPTY_TABLES={len(result['empty_tables'])} HASH_UNCHANGED={result['database_hash_unchanged']}")
    print("Send DB01_AUDIT_SUMMARY.txt and DB01_AUDIT.json (or paste summary if file transfer is unavailable).")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
