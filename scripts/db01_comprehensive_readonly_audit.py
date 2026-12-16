#!/usr/bin/env python3
import os
import sys
import json
import sqlite3
import hashlib
import traceback
from datetime import datetime, timezone

ROOT = os.path.abspath(os.getcwd())
DB = os.path.join(ROOT, "database", "behzad_ai.sqlite3")
OUT = os.path.join(ROOT, "PROJECT_CONTROL", "DB_AUDITS")

def qident(value):
    return '"' + str(value).replace('"', '""') + '"'

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    os.makedirs(OUT, exist_ok=True)

    if not os.path.isfile(DB):
        raise FileNotFoundError("DATABASE_NOT_FOUND: " + DB)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    json_path = os.path.join(OUT, f"DB01_COMPREHENSIVE_{stamp}.json")
    txt_path = os.path.join(OUT, f"DB01_COMPREHENSIVE_{stamp}.txt")

    db_uri = "file:" + DB.replace("?", "%3F") + "?mode=ro"
    con = sqlite3.connect(db_uri, uri=True, timeout=30)
    con.row_factory = sqlite3.Row

    report = {
        "package": "DB-01",
        "audit": "COMPREHENSIVE_READ_ONLY",
        "status": "RUNNING",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "database": DB,
        "database_size_bytes": os.path.getsize(DB),
        "database_sha256_before": sha256_file(DB),
        "sqlite_version": sqlite3.sqlite_version,
        "python_version": sys.version,
        "read_only": True,
        "schema_version": None,
        "integrity_check": [],
        "foreign_key_violations": [],
        "database_objects": [],
        "tables": [],
        "views": [],
        "triggers": [],
        "indexes": [],
        "empty_tables": [],
        "tables_with_data": [],
        "errors": []
    }

    try:
        con.execute("PRAGMA query_only=ON")

        report["schema_version"] = con.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        report["application_id"] = con.execute(
            "PRAGMA application_id"
        ).fetchone()[0]

        report["journal_mode"] = con.execute(
            "PRAGMA journal_mode"
        ).fetchone()[0]

        report["page_size"] = con.execute(
            "PRAGMA page_size"
        ).fetchone()[0]

        report["page_count"] = con.execute(
            "PRAGMA page_count"
        ).fetchone()[0]

        report["freelist_count"] = con.execute(
            "PRAGMA freelist_count"
        ).fetchone()[0]

        report["integrity_check"] = [
            r[0] for r in con.execute("PRAGMA integrity_check").fetchall()
        ]

        fk_rows = con.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        report["foreign_key_violations"] = [
            dict(r) for r in fk_rows[:5000]
        ]
        report["foreign_key_violation_count"] = len(fk_rows)

        objects = con.execute("""
            SELECT type, name, tbl_name, sql
            FROM sqlite_master
            WHERE name NOT LIKE 'sqlite_%'
            ORDER BY type, name
        """).fetchall()

        for obj in objects:
            item = dict(obj)
            report["database_objects"].append(item)

            if item["type"] == "view":
                report["views"].append(item)
            elif item["type"] == "trigger":
                report["triggers"].append(item)
            elif item["type"] == "index":
                report["indexes"].append(item)

        table_names = [
            r["name"] for r in con.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type='table'
                  AND name NOT LIKE 'sqlite_%'
                ORDER BY name
            """)
        ]

        for table_name in table_names:
            qt = qident(table_name)

            table_info = con.execute(
                f"PRAGMA table_xinfo({qt})"
            ).fetchall()

            columns = []
            for c in table_info:
                columns.append({
                    "cid": c["cid"],
                    "name": c["name"],
                    "type": c["type"],
                    "notnull": c["notnull"],
                    "default": c["dflt_value"],
                    "primary_key_position": c["pk"],
                    "hidden": c["hidden"]
                })

            row_count = con.execute(
                f"SELECT COUNT(*) FROM {qt}"
            ).fetchone()[0]

            column_stats = []

            if row_count and columns:
                expressions = []
                for i, col in enumerate(columns):
                    qc = qident(col["name"])
                    expressions.append(
                        f"SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END)"
                        f" AS n{i}"
                    )
                    if "CHAR" in col["type"].upper() or \
                       "TEXT" in col["type"].upper() or \
                       "CLOB" in col["type"].upper():
                        expressions.append(
                            f"SUM(CASE WHEN {qc} IS NOT NULL "
                            f"AND TRIM(CAST({qc} AS TEXT))='' "
                            f"THEN 1 ELSE 0 END) AS e{i}"
                        )

                aggregate = con.execute(
                    f"SELECT {', '.join(expressions)} FROM {qt}"
                ).fetchone()

                pos = 0
                for col in columns:
                    null_count = aggregate[pos] or 0
                    pos += 1
                    empty_count = None
                    if ("CHAR" in col["type"].upper()
                        or "TEXT" in col["type"].upper()
                        or "CLOB" in col["type"].upper()):
                        empty_count = aggregate[pos] or 0
                        pos += 1

                    column_stats.append({
                        "column": col["name"],
                        "null_count": null_count,
                        "empty_text_count": empty_count
                    })
            else:
                for col in columns:
                    column_stats.append({
                        "column": col["name"],
                        "null_count": None,
                        "empty_text_count": None
                    })

            foreign_keys = [
                dict(r) for r in con.execute(
                    f"PRAGMA foreign_key_list({qt})"
                ).fetchall()
            ]

            indexes = []
            for idx in con.execute(
                f"PRAGMA index_list({qt})"
            ).fetchall():
                idx_data = dict(idx)
                idx_name = idx["name"]
                idx_data["columns"] = [
                    dict(x) for x in con.execute(
                        f"PRAGMA index_info({qident(idx_name)})"
                    ).fetchall()
                ]
                idx_data["sql"] = con.execute(
                    "SELECT sql FROM sqlite_master "
                    "WHERE type='index' AND name=?",
                    (idx_name,)
                ).fetchone()[0]
                indexes.append(idx_data)

            table_sql_row = con.execute(
                "SELECT sql FROM sqlite_master "
                "WHERE type='table' AND name=?",
                (table_name,)
            ).fetchone()

            item = {
                "name": table_name,
                "row_count": row_count,
                "column_count": len(columns),
                "columns": columns,
                "column_statistics": column_stats,
                "foreign_keys": foreign_keys,
                "indexes": indexes,
                "create_sql": table_sql_row[0] if table_sql_row else None
            }

            report["tables"].append(item)

            if row_count == 0:
                report["empty_tables"].append(table_name)
            else:
                report["tables_with_data"].append({
                    "name": table_name,
                    "row_count": row_count
                })

        report["table_count"] = len(report["tables"])
        report["view_count"] = len(report["views"])
        report["trigger_count"] = len(report["triggers"])
        report["index_count"] = len(report["indexes"])
        report["empty_table_count"] = len(report["empty_tables"])
        report["tables_with_data_count"] = len(
            report["tables_with_data"]
        )
        report["total_rows_across_tables"] = sum(
            t["row_count"] for t in report["tables"]
        )

        report["database_sha256_after"] = sha256_file(DB)
        report["database_file_unchanged"] = (
            report["database_sha256_before"]
            == report["database_sha256_after"]
        )

        report["status"] = (
            "PASS_READ_ONLY"
            if report["integrity_check"] == ["ok"]
            and report["database_file_unchanged"]
            else "REVIEW_REQUIRED"
        )

    except Exception as exc:
        report["status"] = "FAILED"
        report["errors"].append({
            "error": str(exc),
            "traceback": traceback.format_exc()
        })
    finally:
        con.close()

    report["finished_utc"] = datetime.now(timezone.utc).isoformat()

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    lines = [
        "BEHZAD_AI DATABASE AUDIT — DB-01",
        "=" * 65,
        f"STATUS: {report['status']}",
        f"DATABASE: {DB}",
        f"SIZE: {report['database_size_bytes']:,} bytes",
        f"SHA256 BEFORE: {report['database_sha256_before']}",
        f"SHA256 AFTER:  {report.get('database_sha256_after', 'N/A')}",
        f"UNCHANGED: {report.get('database_file_unchanged', False)}",
        f"SQLITE VERSION: {report['sqlite_version']}",
        f"SCHEMA VERSION: {report.get('schema_version')}",
        f"JOURNAL MODE: {report.get('journal_mode')}",
        "",
        f"TABLES: {report.get('table_count', 0)}",
        f"VIEWS: {report.get('view_count', 0)}",
        f"TRIGGERS: {report.get('trigger_count', 0)}",
        f"INDEXES: {report.get('index_count', 0)}",
        f"EMPTY TABLES: {report.get('empty_table_count', 0)}",
        f"TOTAL ROWS: {report.get('total_rows_across_tables', 0):,}",
        "",
        "INTEGRITY CHECK:",
        str(report.get("integrity_check")),
        f"FOREIGN KEY VIOLATIONS: "
        f"{report.get('foreign_key_violation_count', 0)}",
        "",
        "TABLE INVENTORY",
        "-" * 65
    ]

    for t in report.get("tables", []):
        lines.append(
            f"\n[{t['name']}] rows={t['row_count']} "
            f"columns={t['column_count']}"
        )
        for c in t["columns"]:
            lines.append(
                f"  {c['name']} | {c['type']} | "
                f"NOT NULL={c['notnull']} | PK={c['primary_key_position']}"
            )
        for s in t["column_statistics"]:
            if s["null_count"] or s["empty_text_count"]:
                lines.append(
                    f"  DATA_GAP {s['column']}: "
                    f"NULL={s['null_count']} "
                    f"EMPTY={s['empty_text_count']}"
                )
        for fk in t["foreign_keys"]:
            lines.append(
                f"  FK: {fk['from']} -> "
                f"{fk['table']}.{fk['to']}"
            )
        for idx in t["indexes"]:
            cols = ",".join(
                x["name"] for x in idx["columns"]
            )
            lines.append(
                f"  INDEX: {idx['name']} "
                f"unique={idx['unique']} columns={cols}"
            )

    lines += [
        "",
        "EMPTY TABLES",
        "-" * 65,
        *report.get("empty_tables", []),
        "",
        "DATABASE OBJECTS",
        "-" * 65
    ]

    for obj in report.get("database_objects", []):
        lines.append(
            f"{obj['type']} | {obj['name']} | table={obj['tbl_name']}"
        )

    lines += [
        "",
        "ERRORS",
        "-" * 65,
        json.dumps(report.get("errors", []), ensure_ascii=False, indent=2),
        "",
        f"JSON REPORT: {json_path}",
        f"TEXT REPORT: {txt_path}"
    ]

    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print("\n".join(lines[:25]))
    print("\nREPORTS:")
    print(json_path)
    print(txt_path)
    print("\nDB01_STATUS:", report["status"])

    return 0 if report["status"] == "PASS_READ_ONLY" else 2

if __name__ == "__main__":
    sys.exit(main())
