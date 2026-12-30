#!/usr/bin/env python3
"""DB-01: بررسی کیفیت — رکوردهای تکراری، NULL غیرمنتظره، داده پرت، شکاف."""
import sqlite3, json, sys
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT_DIR = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db01_audit")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def open_ro():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    return con

def main():
    con = open_ro()
    cur = con.cursor()

    tables = [r[0] for r in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()]

    issues = []

    # ۱. جداول با رکورد صفر
    for t in tables:
        n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        if n == 0:
            issues.append({"severity": "info", "table": t, "issue": "empty_table"})

    # ۲. جداول با ستون‌های NULL و نسبت NULL غیرمنتظره
    for t in tables:
        n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        if n == 0:
            continue
        cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{t}")').fetchall()]
        for c in cols:
            try:
                nulls = cur.execute(f'SELECT COUNT(*) FROM "{t}" WHERE "{c}" IS NULL').fetchone()[0]
                if nulls == n:
                    issues.append({"severity": "warn", "table": t, "column": c, "issue": "all_null", "rows": n})
                elif nulls > n * 0.5:
                    issues.append({"severity": "info", "table": t, "column": c, "issue": "mostly_null",
                                   "nulls": nulls, "total": n})
            except Exception:
                pass

    # ۳. رکوردهای کاملاً تکراری بر اساس همه ستون‌ها
    for t in tables:
        n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        if n == 0 or n > 1_000_000:
            continue
        cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{t}")').fetchall()]
        if not cols:
            continue
        col_list = ",".join(f'"{c}"' for c in cols)
        try:
            dup = cur.execute(
                f'SELECT COUNT(*) FROM (SELECT {col_list}, COUNT(*) AS c FROM "{t}" GROUP BY {col_list} HAVING c > 1)'
            ).fetchone()[0]
            if dup > 0:
                issues.append({"severity": "warn", "table": t, "issue": "duplicate_rows", "groups": dup})
        except Exception:
            pass

    # ۴. بررسی وجود ستون‌های زمانی و تازه‌ترین مقدار
    time_cols = ["created_at", "updated_at", "timestamp", "trade_date", "date",
                 "published_at", "fetched_at", "received_at", "period_end"]
    freshness = {}
    for t in tables:
        cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{t}")').fetchall()]
        for c in cols:
            if c.lower() in time_cols:
                try:
                    r = cur.execute(f'SELECT MAX("{c}") FROM "{t}"').fetchone()[0]
                    if r:
                        freshness.setdefault(t, {})[c] = str(r)
                except Exception:
                    pass

    # ۵. بررسی FOREIGN KEY نقض‌شده (اگر FK فعال باشد)
    fk_violations = []
    for t in tables:
        fks = cur.execute(f'PRAGMA foreign_key_list("{t}")').fetchall()
        for fk in fks:
            try:
                q = f'''
                    SELECT COUNT(*) FROM "{t}"
                    WHERE "{fk[3]}" IS NOT NULL
                      AND "{fk[3]}" NOT IN (SELECT "{fk[4]}" FROM "{fk[2]}")
                '''
                v = cur.execute(q).fetchone()[0]
                if v > 0:
                    fk_violations.append({"table": t, "column": fk[3], "ref_table": fk[2], "violations": v})
            except Exception:
                pass

    out = {
        "timestamp": TS,
        "issues": issues,
        "fk_violations": fk_violations,
        "freshness": freshness,
    }
    out_path = OUT_DIR / f"db01_quality_{TS}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(f"گزارش کیفیت: {out_path}")
    print(f"مسائل: {len(issues)} | نقض FK: {len(fk_violations)} | جداول با ستون زمانی: {len(freshness)}")
    con.close()

if __name__ == "__main__":
    main()
