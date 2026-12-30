#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BEHZAD_AI — DB-01: Database Audit (READ-ONLY)
Purpose: audit schema & counts without any write.
"""

import os
import sys
import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH_DEFAULT = os.environ.get("BEHZAD_DB_PATH", "data/db/behzad_ai.db")
REPORT_DIR = Path("data/reports/audit")


def _quote(name):
    return '"' + name.replace('"', '""') + '"'


def audit_database(db_path):
    if not os.path.exists(db_path):
        return {"error": "Database not found: " + db_path, "db_path": db_path}

    uri = "file:" + db_path + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    report = {
        "audit_time": datetime.now().isoformat(timespec="seconds"),
        "db_path": os.path.abspath(db_path),
        "db_size_bytes": os.path.getsize(db_path),
        "tables": [],
        "empty_tables": [],
        "foreign_keys": [],
        "indexes": [],
        "errors": [],
    }

    for pragma in ("user_version", "journal_mode", "foreign_keys", "page_size", "page_count"):
        try:
            cur.execute("PRAGMA " + pragma)
            row = cur.fetchone()
            report["pragma_" + pragma] = row[0] if row else None
        except Exception as e:
            report["errors"].append("PRAGMA " + pragma + " failed: " + str(e))

    try:
        cur.execute("PRAGMA integrity_check")
        report["integrity_check"] = [r[0] for r in cur.fetchall()]
    except Exception as e:
        report["integrity_check"] = []
        report["errors"].append("integrity_check failed: " + str(e))

    cur.execute(
        "SELECT name, sql FROM sqlite_master "
        "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    )
    for t in cur.fetchall():
        tname = t["name"]
        tsql = t["sql"]

        try:
            cur.execute("PRAGMA table_info(" + _quote(tname) + ")")
            columns = []
            for c in cur.fetchall():
                columns.append({
                    "cid": c["cid"],
                    "name": c["name"],
                    "type": c["type"],
                    "notnull": bool(c["notnull"]),
                    "default": c["dflt_value"],
                    "pk": bool(c["pk"]),
                })
        except Exception as e:
            columns = []
            report["errors"].append("table_info failed " + tname + ": " + str(e))

        try:
            cur.execute("SELECT COUNT(*) AS cnt FROM " + _quote(tname))
            count = cur.fetchone()["cnt"]
        except Exception as e:
            count = -1
            report["errors"].append("count failed " + tname + ": " + str(e))

        report["tables"].append({
            "name": tname,
            "row_count": count,
            "column_count": len(columns),
            "columns": columns,
            "sql": tsql,
        })

        if count == 0:
            report["empty_tables"].append(tname)

        try:
            cur.execute("PRAGMA foreign_key_list(" + _quote(tname) + ")")
            for fk in cur.fetchall():
                report["foreign_keys"].append({
                    "table": tname,
                    "column": fk["from"],
                    "ref_table": fk["table"],
                    "ref_column": fk["to"],
                    "on_update": fk["on_update"],
                    "on_delete": fk["on_delete"],
                })
        except Exception as e:
            report["errors"].append("fk_list failed " + tname + ": " + str(e))

        try:
            cur.execute("PRAGMA index_list(" + _quote(tname) + ")")
            for idx in cur.fetchall():
                report["indexes"].append({
                    "table": tname,
                    "name": idx["name"],
                    "unique": bool(idx["unique"]),
                    "origin": idx["origin"],
                })
        except Exception as e:
            report["errors"].append("index_list failed " + tname + ": " + str(e))

    cur.execute("SELECT name FROM sqlite_master WHERE type='view' ORDER BY name")
    report["views"] = [r["name"] for r in cur.fetchall()]

    cur.execute("SELECT name, tbl_name FROM sqlite_master WHERE type='trigger' ORDER BY name")
    report["triggers"] = [{"name": r["name"], "table": r["tbl_name"]} for r in cur.fetchall()]

    conn.close()
    return report


def write_markdown(report, out_path):
    L = []
    L.append("# BEHZAD_AI — DB-01 Database Audit Report")
    L.append("")
    L.append("**Audit time:** `" + report["audit_time"] + "`  ")
    L.append("**DB path:** `" + report["db_path"] + "`  ")
    size_mb = report["db_size_bytes"] / 1024 / 1024
    L.append("**DB size:** " + str(report["db_size_bytes"]) + " bytes (" + str(round(size_mb, 2)) + " MB)  ")
    L.append("**SQLite user_version:** `" + str(report.get("pragma_user_version")) + "`  ")
    L.append("**journal_mode:** `" + str(report.get("pragma_journal_mode")) + "`  ")
    L.append("**foreign_keys enabled:** `" + str(report.get("pragma_foreign_keys")) + "`  ")
    L.append("")

    L.append("## Integrity check")
    for r in report.get("integrity_check", []):
        L.append("- " + str(r))
    L.append("")

    total_tables = len(report["tables"])
    empty = len(report["empty_tables"])
    non_empty = total_tables - empty
    total_records = sum(t["row_count"] for t in report["tables"] if t["row_count"] > 0)
    L.append("## Summary")
    L.append("")
    L.append("| Metric | Value |")
    L.append("|--------|-------|")
    L.append("| Tables total | **" + str(total_tables) + "** |")
    L.append("| Tables empty | **" + str(empty) + "** |")
    L.append("| Tables with data | **" + str(non_empty) + "** |")
    L.append("| Total records | **" + str(total_records) + "** |")
    L.append("| Foreign keys | **" + str(len(report["foreign_keys"])) + "** |")
    L.append("| Indexes | **" + str(len(report["indexes"])) + "** |")
    L.append("| Views | **" + str(len(report.get("views", []))) + "** |")
    L.append("| Triggers | **" + str(len(report.get("triggers", []))) + "** |")
    L.append("")

    L.append("## Table inventory")
    L.append("")
    L.append("| # | Table | Rows | Cols | Status |")
    L.append("|---|-------|------|------|--------|")
    for i, t in enumerate(report["tables"], 1):
        status = "EMPTY" if t["row_count"] == 0 else "OK"
        L.append("| " + str(i) + " | `" + t["name"] + "` | " +
                 str(t["row_count"]) + " | " + str(t["column_count"]) + " | " + status + " |")
    L.append("")

    if report["empty_tables"]:
        L.append("## Empty tables (candidates for DB-02..DB-11)")
        L.append("")
        for t in report["empty_tables"]:
            L.append("- `" + t + "`")
        L.append("")

    if report["foreign_keys"]:
        L.append("## Foreign keys")
        L.append("")
        L.append("| From table | From col | Ref table | Ref col | On delete |")
        L.append("|-----------|----------|-----------|---------|-----------|")
        for fk in report["foreign_keys"]:
            L.append("| `" + fk["table"] + "` | `" + fk["column"] + "` | `" +
                     fk["ref_table"] + "` | `" + fk["ref_column"] + "` | " +
                     str(fk["on_delete"]) + " |")
        L.append("")

    if report["indexes"]:
        L.append("## Indexes")
        L.append("")
        L.append("| Table | Index | Unique | Origin |")
        L.append("|-------|-------|--------|--------|")
        for idx in report["indexes"]:
            L.append("| `" + idx["table"] + "` | `" + idx["name"] + "` | " +
                     ("yes" if idx["unique"] else "no") + " | " + idx["origin"] + " |")
        L.append("")

    if report["errors"]:
        L.append("## Errors")
        L.append("")
        for e in report["errors"]:
            L.append("- " + e)
        L.append("")

    out_path.write_text("\n".join(L), encoding="utf-8")


def main():
    db_path = sys.argv[1] if len(sys.argv) > 1 else DB_PATH_DEFAULT
    print("[DB-01] Auditing: " + db_path)
    if not os.path.exists(db_path):
        print("[DB-01] ERROR: database not found -> " + db_path)
        return 1

    report = audit_database(db_path)
    if "error" in report:
        print("[DB-01] ERROR: " + report["error"])
        return 1

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = REPORT_DIR / ("db01_audit_" + stamp + ".json")
    md_path = REPORT_DIR / ("db01_audit_" + stamp + ".md")

    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    write_markdown(report, md_path)

    total = len(report["tables"])
    empty = len(report["empty_tables"])
    recs = sum(t["row_count"] for t in report["tables"] if t["row_count"] > 0)

    print("[DB-01] Tables: " + str(total) + " | Empty: " + str(empty) +
          " | Records: " + str(recs))
    print("[DB-01] FKs: " + str(len(report["foreign_keys"])) +
          " | Indexes: " + str(len(report["indexes"])))
    print("[DB-01] JSON -> " + str(json_path))
    print("[DB-01] MD   -> " + str(md_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
