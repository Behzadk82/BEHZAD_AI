#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Non-destructive, read-only baseline audit for the live BEHZAD_AI SQLite DB."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, sqlite3, sys
from pathlib import Path

OPERATIONAL_TABLES = [
    "instruments", "instrument_identity_registry", "instrument_identity_aliases",
    "company_identity_registry", "market_observations", "market_data_records",
    "market_data_batches", "company_documents", "codal_extracted_statements",
    "codal_extracted_statement_rows", "data_sources", "ingestion_runs",
    "data_quality_issues", "market_data_quality_issues", "source_checkpoints",
    "indicator_values", "indicator_value_outputs", "macro_observations",
    "market_events", "market_sentiment_items", "microstructure_order_book_snapshots",
    "microstructure_trade_batches", "derivative_quotes", "industry_company_observations",
]
IMPORTANT_TABLES = {
    "instruments", "instrument_identity_registry", "instrument_identity_aliases",
    "market_observations", "market_data_records", "market_data_batches",
    "company_documents", "codal_extracted_statements", "codal_extracted_statement_rows",
    "data_sources", "ingestion_runs", "data_quality_issues", "source_checkpoints",
}
def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
def jsonable(v):
    if isinstance(v, bytes): return v.hex()
    return v
def safe_rows(conn, sql, args=()):
    try:
        return [{k: jsonable(row[k]) for k in row.keys()} for row in conn.execute(sql, args).fetchall()]
    except sqlite3.Error as e:
        return {"error": str(e)}
def table_names(conn):
    return [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    )]
def audit(db_path: Path, out_dir: Path):
    db_path = db_path.expanduser().resolve()
    if not db_path.is_file():
        raise FileNotFoundError(f"Database file not found: {db_path}")
    out_dir.mkdir(parents=True, exist_ok=True)
    before_hash = sha256_file(db_path)
    uri = db_path.as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA query_only=ON")
        integrity_rows = safe_rows(conn, "PRAGMA integrity_check")
        fk_rows = safe_rows(conn, "PRAGMA foreign_key_check")
        names = table_names(conn)
        tables = {}
        for name in names:
            quoted = '"' + name.replace('"', '""') + '"'
            count = safe_rows(conn, f"SELECT COUNT(*) AS n FROM {quoted}")
            cols = safe_rows(conn, f"PRAGMA table_info({quoted})")
            fks = safe_rows(conn, f"PRAGMA foreign_key_list({quoted})")
            indexes = safe_rows(conn, f"PRAGMA index_list({quoted})")
            tables[name] = {
                "row_count": count[0]["n"] if isinstance(count, list) and count else None,
                "columns": cols, "foreign_keys": fks, "indexes": indexes,
            }
        table_set = set(names)
        summary_counts = {}
        for t in OPERATIONAL_TABLES:
            if t in table_set:
                summary_counts[t] = tables[t]["row_count"]
        empty_operational = [t for t, n in summary_counts.items() if n == 0]
        nonempty_operational = {t:n for t,n in summary_counts.items() if n and n > 0}
        observations_by_type = safe_rows(conn, """
            SELECT observation_type, COUNT(*) AS records,
                   COUNT(DISTINCT instrument_id) AS instruments
            FROM market_observations GROUP BY observation_type ORDER BY observation_type
        """) if "market_observations" in table_set else []
        history_coverage = safe_rows(conn, """
            SELECT instrument_id, COUNT(*) AS records,
                   MIN(trading_date) AS first_date, MAX(trading_date) AS last_date,
                   COUNT(DISTINCT trading_date) AS unique_dates
            FROM market_observations
            WHERE lower(COALESCE(observation_type,'')) LIKE '%history%'
               OR lower(COALESCE(observation_type,'')) LIKE '%daily%'
            GROUP BY instrument_id ORDER BY records DESC, instrument_id
            LIMIT 200
        """) if "market_observations" in table_set else []
        # Fallback schema-aware coverage if the preferred date field differs.
        if isinstance(history_coverage, dict) or (not history_coverage and "market_observations" in table_set):
            cols = {x["name"] for x in tables["market_observations"]["columns"]}
            date_col = next((x for x in ("trading_date","date","trade_date","observation_date") if x in cols), None)
            inst_col = next((x for x in ("instrument_id","ins_code","symbol_id") if x in cols), None)
            typ_col = "observation_type" if "observation_type" in cols else None
            if date_col and inst_col:
                q = f'SELECT "{inst_col}" AS instrument_id, COUNT(*) AS records, MIN("{date_col}") AS first_date, MAX("{date_col}") AS last_date, COUNT(DISTINCT "{date_col}") AS unique_dates FROM market_observations'
                if typ_col: q += " WHERE lower(COALESCE(observation_type,'')) LIKE '%history%' OR lower(COALESCE(observation_type,'')) LIKE '%daily%'"
                q += f' GROUP BY "{inst_col}" ORDER BY records DESC LIMIT 200'
                history_coverage = safe_rows(conn, q)
        source_rows = safe_rows(conn, "SELECT * FROM data_sources LIMIT 200") if "data_sources" in table_set else []
        ingestion_rows = safe_rows(conn, "SELECT * FROM ingestion_runs ORDER BY rowid DESC LIMIT 100") if "ingestion_runs" in table_set else []
        quality_rows = safe_rows(conn, """
            SELECT issue_code, severity, COUNT(*) AS records
            FROM data_quality_issues GROUP BY issue_code, severity ORDER BY records DESC
        """) if "data_quality_issues" in table_set and {"issue_code","severity"}.issubset({c["name"] for c in tables["data_quality_issues"]["columns"]}) else []
        migrations = safe_rows(conn, "SELECT * FROM schema_migrations ORDER BY version") if "schema_migrations" in table_set else []
        pragmas = {}
        for p in ("user_version","schema_version","page_count","page_size","freelist_count","journal_mode","foreign_keys"):
            try: pragmas[p] = conn.execute(f"PRAGMA {p}").fetchone()[0]
            except Exception as e: pragmas[p] = str(e)
        # Discover relationships between operational tables from actual FK declarations.
        relationship_map = []
        for child, meta in tables.items():
            for fk in meta["foreign_keys"] if isinstance(meta["foreign_keys"], list) else []:
                relationship_map.append({
                    "child_table": child, "child_column": fk.get("from"),
                    "parent_table": fk.get("table"), "parent_column": fk.get("to")
                })
        after_hash = sha256_file(db_path)
        report = {
            "report_type": "BEHZAD_AI_DB01_READ_ONLY_BASELINE",
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "database_path": str(db_path),
            "database_size_bytes": db_path.stat().st_size,
            "database_sha256_before": before_hash,
            "database_sha256_after": after_hash,
            "database_file_unchanged": before_hash == after_hash,
            "sqlite_version": sqlite3.sqlite_version,
            "python_version": sys.version,
            "read_only": True,
            "integrity_check": integrity_rows,
            "foreign_key_violations": fk_rows,
            "pragmas": pragmas,
            "table_count": len(names),
            "table_names": names,
            "table_details": tables,
            "operational_table_counts": summary_counts,
            "empty_operational_tables": empty_operational,
            "nonempty_operational_tables": nonempty_operational,
            "observation_type_distribution": observations_by_type,
            "history_coverage_by_instrument": history_coverage,
            "data_sources": source_rows,
            "latest_ingestion_runs": ingestion_rows,
            "data_quality_distribution": quality_rows,
            "schema_migrations": migrations,
            "foreign_key_relationship_map": relationship_map,
            "acceptance_notes": [
                "This audit is read-only and does not run migrations, installers, ingestion, or repair operations.",
                "A non-empty table does not prove complete coverage, source validity, or freshness.",
                "An empty table is a persistence gap only where the corresponding feature/source is expected and available.",
                "Missing live source access must remain AWAITING_SOURCE; synthetic market data is not acceptable."
            ]
        }
        stamp = dt.datetime.now().strftime("%Y%m%dT%H%M%S")
        jp = out_dir / f"DB01_BASELINE_{stamp}.json"
        mp = out_dir / f"DB01_BASELINE_{stamp}.md"
        jp.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        lines = [
            "# BEHZAD_AI — DB-01 Read-only Baseline",
            "",
            f"- زمان: {report['generated_at']}",
            f"- مسیر DB: `{db_path}`",
            f"- اندازه: {report['database_size_bytes']:,} bytes",
            f"- تعداد جدول‌ها: **{len(names)}**",
            f"- Integrity: **{integrity_rows[0].get('integrity_check') if isinstance(integrity_rows,list) and integrity_rows else integrity_rows}**",
            f"- خطای Foreign Key: **{len(fk_rows) if isinstance(fk_rows,list) else 'نامشخص'}**",
            f"- فایل بدون تغییر: **{report['database_file_unchanged']}**",
            "",
            "## شمار رکورد جدول‌های عملیاتی",
            "| جدول | رکورد | وضعیت |",
            "|---|---:|---|",
        ]
        for t,n in summary_counts.items():
            lines.append(f"| `{t}` | {n} | {'خالی' if n == 0 else 'دارای داده'} |")
        lines += ["", "## جدول‌های عملیاتی خالی"]
        lines += [f"- `{t}`" for t in empty_operational] or ["- موردی نیست"]
        lines += ["", "## توزیع نوع مشاهده بازار", "| نوع | رکورد | نماد |", "|---|---:|---:|"]
        if isinstance(observations_by_type, list):
            lines += [f"| {r.get('observation_type')} | {r.get('records')} | {r.get('instruments')} |" for r in observations_by_type]
        lines += ["", "## پوشش تاریخچه (حداکثر ۲۰۰ نماد)", "| شناسه | رکورد | تاریخ شروع | تاریخ پایان | روز یکتا |", "|---|---:|---|---|---:|"]
        if isinstance(history_coverage, list):
            lines += [f"| {r.get('instrument_id')} | {r.get('records')} | {r.get('first_date')} | {r.get('last_date')} | {r.get('unique_dates')} |" for r in history_coverage]
        lines += ["", "## کیفیت داده"]
        if isinstance(quality_rows, list) and quality_rows:
            lines += ["| کد | شدت | تعداد |", "|---|---|---:|"] + [f"| {r.get('issue_code')} | {r.get('severity')} | {r.get('records')} |" for r in quality_rows]
        else: lines += ["- داده‌ای برای توزیع کیفیت در دسترس نیست یا ساختار ستون‌ها متفاوت است."]
        lines += ["", "## آخرین اجراهای ورود داده", "```json", json.dumps(ingestion_rows, ensure_ascii=False, indent=2, default=str), "```", "", "## منابع داده", "```json", json.dumps(source_rows, ensure_ascii=False, indent=2, default=str), "```", "", "## جزئیات کامل"]
        lines += [f"- گزارش JSON شامل ستون‌ها، ایندکس‌ها، روابط و تمام شمارش جدول‌ها: `{jp.name}`", "- این گزارش هیچ تغییری در پایگاه داده ایجاد نمی‌کند."]
        mp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return jp, mp, report
    finally:
        conn.close()

def main():
    p = argparse.ArgumentParser(description="Read-only BEHZAD_AI DB baseline audit")
    p.add_argument("--db", default=None, help="Path to live SQLite DB")
    p.add_argument("--out", default="PROJECT_CONTROL/DB_AUDITS", help="Output directory")
    args = p.parse_args()
    root = Path.cwd()
    db = Path(args.db) if args.db else root / "database" / "behzad_ai.sqlite3"
    jp, mp, report = audit(db, root / args.out)
    print(json.dumps({
        "status": "PASS" if report["database_file_unchanged"] else "WARNING",
        "read_only": True,
        "table_count": report["table_count"],
        "integrity_check": report["integrity_check"],
        "foreign_key_violations": len(report["foreign_key_violations"]) if isinstance(report["foreign_key_violations"], list) else None,
        "empty_operational_tables": report["empty_operational_tables"],
        "json_report": str(jp),
        "markdown_report": str(mp),
        "database_file_unchanged": report["database_file_unchanged"]
    }, ensure_ascii=False, indent=2))
    return 0 if report["database_file_unchanged"] else 2
if __name__ == "__main__":
    raise SystemExit(main())
