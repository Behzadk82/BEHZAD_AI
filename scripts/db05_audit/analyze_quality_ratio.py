#!/usr/bin/env python3
"""تحلیل 4.5M quality issue: کدام rule، نسبت به رکورد."""
import sqlite3, json
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db05_audit")
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=60)
con.row_factory = sqlite3.Row
cur = con.cursor()

# ستون‌های جدول
cols = [r[1] for r in cur.execute("PRAGMA table_info(market_data_quality_issues)").fetchall()]
print("=== market_data_quality_issues columns ===")
for c in cols:
    print(f"  {c}")

# نمونه کامل
print("\n=== نمونه ۵ رکورد ===")
for r in cur.execute("SELECT * FROM market_data_quality_issues LIMIT 5").fetchall():
    print(dict(r))

# پیدا کردن ستون‌های دسته‌بندی
type_cols = [c for c in cols if any(k in c.lower() for k in ["type", "code", "rule", "category", "kind", "name"])]
print(f"\nستون‌های نوع: {type_cols}")

for col in type_cols:
    print(f"\n=== توزیع {col} (top 25) ===")
    try:
        for r in cur.execute(f'SELECT "{col}", COUNT(*) as n FROM market_data_quality_issues GROUP BY "{col}" ORDER BY n DESC LIMIT 25').fetchall():
            print(f"  {r[1]:>10}  {r[0]}")
    except Exception as e:
        print(f"  ERROR: {e}")

# نسبت به history
print("\n=== بررسی رکوردهای issue ===")
rec_col = None
for c in cols:
    if "record" in c.lower() or "target" in c.lower() or "entity" in c.lower():
        rec_col = c; break

if rec_col:
    print(f"  ستون رکورد: {rec_col}")
    distinct_targets = cur.execute(f'SELECT COUNT(DISTINCT "{rec_col}") FROM market_data_quality_issues').fetchone()[0]
    print(f"  distinct targets: {distinct_targets}")
    print(f"  total issues: {cur.execute('SELECT COUNT(*) FROM market_data_quality_issues').fetchone()[0]}")
    print(f"  نسبت: {cur.execute(f'SELECT COUNT(*) FROM market_data_quality_issues').fetchone()[0] / distinct_targets:.2f} issue per target")

# بررسی همپوشانی با market_history_records
try:
    shared = cur.execute("""
        SELECT COUNT(DISTINCT q.instrument_id) FROM market_data_quality_issues q
        WHERE q.instrument_id IS NOT NULL
    """).fetchone()[0]
    print(f"\n  distinct instruments در issues: {shared}")
except Exception as e:
    print(f"  shared query error: {e}")

con.close()
print(f"\ntimestamp: {TS}")
