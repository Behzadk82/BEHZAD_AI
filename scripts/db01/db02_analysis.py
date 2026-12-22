#!/usr/bin/env python3
"""DB-02: تحلیل عمیق هویت ابزارها — فقط‌خواندنی."""
import sqlite3, json
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db02_analysis")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=30)
con.row_factory = sqlite3.Row
cur = con.cursor()

report = {"timestamp": TS, "tables": {}}

# ۱. instrument_identity_registry
t = "instrument_identity_registry"
cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{t}")').fetchall()]
n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
report["tables"][t] = {"columns": cols, "count": n}

# نمونه رکورد
sample = [dict(r) for r in cur.execute(f'SELECT * FROM "{t}" LIMIT 3').fetchall()]
report["tables"][t]["sample"] = sample

# ستون‌های وضعیت (اگر وجود دارد)
for col in cols:
    if any(k in col.lower() for k in ["status", "type", "market", "instrument"]):
        vals = [r[0] for r in cur.execute(
            f'SELECT DISTINCT "{col}" FROM "{t}" LIMIT 30'
        ).fetchall()]
        report["tables"][t][f"distinct_{col}"] = vals

# ۲. instruments
t = "instruments"
cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{t}")').fetchall()]
n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
report["tables"][t] = {"columns": cols, "count": n, "sample": [dict(r) for r in cur.execute(f'SELECT * FROM "{t}" LIMIT 3').fetchall()]}

# ۳. instrument_identity_aliases
t = "instrument_identity_aliases"
cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{t}")').fetchall()]
n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
report["tables"][t] = {"columns": cols, "count": n, "sample": [dict(r) for r in cur.execute(f'SELECT * FROM "{t}" LIMIT 3').fetchall()]}

# ۴. جدول‌های خالی DB-02
for t in ["company_identity_registry", "identity_resolution_audit", "instrument_company_links", "industry_company_observations"]:
    cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{t}")').fetchall()]
    report["tables"][t] = {"columns": cols, "count": 0}

# ۵. هم‌پوشانی instrument_identity_registry و instruments
try:
    q = '''SELECT COUNT(*) FROM instrument_identity_registry r
           LEFT JOIN instruments i ON r.id = i.id
           WHERE i.id IS NULL'''
    orphan = cur.execute(q).fetchone()[0]
    report["orphan_registry_vs_instruments"] = orphan
except Exception as e:
    report["orphan_check_error"] = str(e)

# ۶. توزیع نوع ابزار (اگر ستون دارد)
for t in ["instruments", "instrument_identity_registry"]:
    cols = report["tables"][t]["columns"]
    for c in cols:
        if "type" in c.lower() or "kind" in c.lower():
            try:
                dist = [dict(r) for r in cur.execute(
                    f'SELECT "{c}", COUNT(*) as n FROM "{t}" GROUP BY "{c}" ORDER BY n DESC LIMIT 20'
                ).fetchall()]
                report["tables"][t][f"distribution_{c}"] = dist
            except Exception:
                pass

# ۷. داده‌های references
for t in ["instruments", "instrument_identity_registry"]:
    cols = report["tables"][t]["columns"]
    if any("tsetmc" in c.lower() for c in cols):
        tsetmc_col = [c for c in cols if "tsetmc" in c.lower()][0]
        try:
            nulls = cur.execute(f'SELECT COUNT(*) FROM "{t}" WHERE "{tsetmc_col}" IS NULL').fetchone()[0]
            report["tables"][t][f"null_{tsetmc_col}"] = nulls
        except Exception:
            pass

out = OUT / f"db02_analysis_{TS}.json"
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2, default=str)

# خلاصه متنی
txt = OUT / f"db02_analysis_{TS}.txt"
with open(txt, "w", encoding="utf-8") as f:
    f.write(f"DB-02 ANALYSIS — {TS}\n\n")
    for t, d in report["tables"].items():
        f.write(f"### {t} ({d['count']} رکورد)\n")
        f.write(f"  ستون‌ها: {', '.join(d['columns'])}\n")
        if d.get("sample"):
            f.write(f"  نمونه: {d['sample'][0]}\n")
        for k, v in d.items():
            if k.startswith("distribution_"):
                f.write(f"  توزیع {k}: {v[:5]}\n")
        f.write("\n")
    f.write(f"orphan registry vs instruments: {report.get('orphan_registry_vs_instruments', 'N/A')}\n")

print(f"گزارش: {out}")
print(f"خلاصه: {txt}")
con.close()
