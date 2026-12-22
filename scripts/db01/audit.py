#!/usr/bin/env python3
"""DB-01: ممیزی فقط‌خواندنی دیتابیس BEHZAD_AI — بدون هیچ تغییری."""
import sqlite3, json, sys, os
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT_DIR = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db01_audit")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def open_ro():
    # اتصال فقط‌خواندنی
    uri = f"file:{DB}?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    return con

def main():
    con = open_ro()
    cur = con.cursor()

    # ۱. متادیتای دیتابیس
    meta = {
        "db_path": DB,
        "db_size_bytes": os.path.getsize(DB),
        "db_size_gb": round(os.path.getsize(DB) / (1024**3), 3),
        "timestamp": TS,
        "sqlite_version": con.execute("SELECT sqlite_version()").fetchone()[0],
        "page_size": con.execute("PRAGMA page_size").fetchone()[0],
        "page_count": con.execute("PRAGMA page_count").fetchone()[0],
        "freelist_count": con.execute("PRAGMA freelist_count").fetchone()[0],
        "journal_mode": con.execute("PRAGMA journal_mode").fetchone()[0],
        "user_version": con.execute("PRAGMA user_version").fetchone()[0],
        "foreign_keys": con.execute("PRAGMA foreign_keys").fetchone()[0],
    }

    # ۲. همه جداول
    tables = [r[0] for r in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()]

    # ۳. تعداد رکورد هر جدول
    table_counts = {}
    for t in tables:
        try:
            table_counts[t] = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        except Exception as e:
            table_counts[t] = f"ERROR: {e}"

    # ۴. ستون‌های هر جدول
    columns = {}
    for t in tables:
        cols = []
        for r in cur.execute(f'PRAGMA table_info("{t}")').fetchall():
            cols.append({
                "cid": r[0], "name": r[1], "type": r[2],
                "notnull": r[3], "default": r[4], "pk": r[5]
            })
        columns[t] = cols

    # ۵. ایندکس‌ها
    indexes = {}
    for t in tables:
        idx = []
        for r in cur.execute(f'PRAGMA index_list("{t}")').fetchall():
            idx_cols = [c[2] for c in cur.execute(f'PRAGMA index_info("{r[1]}")').fetchall()]
            idx.append({"name": r[1], "unique": bool(r[2]), "columns": idx_cols})
        indexes[t] = idx

    # ۶. Foreign Keys
    fks = {}
    for t in tables:
        fk_list = []
        for r in cur.execute(f'PRAGMA foreign_key_list("{t}")').fetchall():
            fk_list.append({
                "from": r[3], "table": r[2], "to": r[4],
                "on_update": r[5], "on_delete": r[6]
            })
        fks[t] = fk_list

    # ۷. جداول خالی
    empty_tables = [t for t, c in table_counts.items() if isinstance(c, int) and c == 0]
    non_empty_tables = [t for t, c in table_counts.items() if isinstance(c, int) and c > 0]

    # ۸. تفکیک بر اساس پیشوند (برای DB-02..DB-11)
    by_prefix = {}
    for t in tables:
        prefix = t.split("_")[0] if "_" in t else t
        by_prefix.setdefault(prefix, []).append(t)

    report = {
        "meta": meta,
        "summary": {
            "total_tables": len(tables),
            "empty_tables": len(empty_tables),
            "non_empty_tables": len(non_empty_tables),
            "total_indexes": sum(len(v) for v in indexes.values()),
            "total_foreign_keys": sum(len(v) for v in fks.values()),
        },
        "tables": {
            "all": tables,
            "empty": empty_tables,
            "non_empty": non_empty_tables,
            "by_prefix": by_prefix,
        },
        "counts": table_counts,
        "columns": columns,
        "indexes": indexes,
        "foreign_keys": fks,
    }

    # نوشتن گزارش JSON
    out = OUT_DIR / f"db01_audit_{TS}.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # گزارش خلاصه متنی
    summary_path = OUT_DIR / f"db01_summary_{TS}.txt"
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write(f"DB-01 AUDIT — {TS}\n")
        f.write(f"DB: {DB}\n")
        f.write(f"Size: {meta['db_size_gb']} GiB\n")
        f.write(f"SQLite: {meta['sqlite_version']}\n")
        f.write(f"Journal mode: {meta['journal_mode']}\n\n")
        f.write(f"جداول: {len(tables)} (خالی: {len(empty_tables)}, پر: {len(non_empty_tables)})\n")
        f.write(f"ایندکس‌ها: {report['summary']['total_indexes']}\n")
        f.write(f"Foreign Keys: {report['summary']['total_foreign_keys']}\n\n")
        f.write("=== جداول پر (بر اساس تعداد رکورد) ===\n")
        for t in sorted(non_empty_tables, key=lambda x: table_counts[x], reverse=True):
            f.write(f"  {table_counts[t]:>10}  {t}\n")
        f.write("\n=== جداول خالی ===\n")
        for t in empty_tables:
            f.write(f"  {t}\n")

    print(f"گزارش کامل:  {out}")
    print(f"خلاصه:       {summary_path}")
    print(f"جداول: {len(tables)} | خالی: {len(empty_tables)} | پر: {len(non_empty_tables)}")
    print(f"ایندکس: {report['summary']['total_indexes']} | FK: {report['summary']['total_foreign_keys']}")
    con.close()

if __name__ == "__main__":
    main()
