#!/usr/bin/env python3
"""DB-05: پوشش تاریخچه بازار + تشخیص ۴.۵M issue کیفی."""
import sqlite3, json
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db05_audit")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=60)
con.row_factory = sqlite3.Row
cur = con.cursor()

report = {"timestamp": TS}

cols = [r[1] for r in cur.execute("PRAGMA table_info(market_history_records)").fetchall()]
report["market_history_columns"] = cols

total = cur.execute("SELECT COUNT(*) FROM market_history_records").fetchone()[0]
unique_inst = cur.execute("SELECT COUNT(DISTINCT instrument_id) FROM market_history_records").fetchone()[0]
report["history_total"] = total
report["history_unique_instruments"] = unique_inst

date_col = None
for c in cols:
    if any(k in c.lower() for k in ["trade_date", "date", "trading_date"]):
        date_col = c; break

if date_col:
    r = cur.execute(f'SELECT MIN("{date_col}"), MAX("{date_col}") FROM market_history_records').fetchone()
    report["history_date_range"] = {"column": date_col, "min": str(r[0]), "max": str(r[1])}

dist = cur.execute("""
    SELECT instrument_id, COUNT(*) as n
    FROM market_history_records GROUP BY instrument_id
    ORDER BY n DESC LIMIT 20
""").fetchall()
report["top_instruments_by_rows"] = [{"instrument_id": r[0], "rows": r[1]} for r in dist]

buckets = cur.execute("""
    SELECT bucket, COUNT(*) as n FROM (
        SELECT instrument_id, COUNT(*) as c,
               CASE WHEN COUNT(*) < 100 THEN '<100'
                    WHEN COUNT(*) < 500 THEN '100-500'
                    WHEN COUNT(*) < 1000 THEN '500-1000'
                    ELSE '1000+' END as bucket
        FROM market_history_records GROUP BY instrument_id
    ) GROUP BY bucket
""").fetchall()
report["coverage_buckets"] = [dict(r) for r in buckets]

q_cols = [r[1] for r in cur.execute("PRAGMA table_info(market_data_quality_issues)").fetchall()]
report["quality_issues_columns"] = q_cols

q_total = cur.execute("SELECT COUNT(*) FROM market_data_quality_issues").fetchone()[0]
report["quality_issues_total"] = q_total

type_col = None
for c in q_cols:
    if any(k in c.lower() for k in ["issue_type", "issue_code", "type", "code", "category", "rule"]):
        type_col = c; break

if type_col:
    dist = cur.execute(f"""
        SELECT "{type_col}", COUNT(*) as n
        FROM market_data_quality_issues
        GROUP BY "{type_col}" ORDER BY n DESC LIMIT 30
    """).fetchall()
    report["quality_issue_types"] = [{"type": r[0], "n": r[1]} for r in dist]

sample = [dict(r) for r in cur.execute("SELECT * FROM market_data_quality_issues LIMIT 5").fetchall()]
report["quality_issue_sample"] = sample

sample_h = [dict(r) for r in cur.execute("SELECT * FROM market_history_records LIMIT 3").fetchall()]
report["history_sample"] = sample_h

dq_cols = [r[1] for r in cur.execute("PRAGMA table_info(data_quality_issues)").fetchall()]
report["data_quality_issues_columns"] = dq_cols
dq_sample = [dict(r) for r in cur.execute("SELECT * FROM data_quality_issues LIMIT 5").fetchall()]
report["data_quality_issues_sample"] = dq_sample

report["coverage_summary"] = {
    "total_instruments": 4655,
    "with_history": unique_inst,
    "without_history": 4655 - unique_inst,
    "coverage_percent": round(unique_inst / 4655 * 100, 2),
}

out = OUT / f"db05_audit_{TS}.json"
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2, default=str)

txt = OUT / f"db05_audit_{TS}.txt"
with open(txt, "w", encoding="utf-8") as f:
    f.write(f"DB-05 AUDIT — {TS}\n\n")
    f.write(f"### market_history_records\n")
    f.write(f"  total: {total}\n")
    f.write(f"  unique instruments: {unique_inst}\n")
    f.write(f"  coverage: {report['coverage_summary']['coverage_percent']}%\n")
    if "history_date_range" in report:
        f.write(f"  date range ({report['history_date_range']['column']}): {report['history_date_range']['min']} → {report['history_date_range']['max']}\n")
    f.write(f"\n### توزیع رکورد (buckets)\n")
    for b in report["coverage_buckets"]:
        f.write(f"  {b['bucket']:<12}  {b['n']} instrument\n")
    f.write(f"\n### top 20 instrument بر اساس رکورد\n")
    for it in report["top_instruments_by_rows"]:
        f.write(f"  {it['rows']:>8}  {it['instrument_id']}\n")
    f.write(f"\n### market_data_quality_issues: {q_total} رکورد\n")
    if type_col and "quality_issue_types" in report:
        f.write(f"  توزیع بر اساس {type_col}:\n")
        for it in report["quality_issue_types"][:20]:
            f.write(f"    {it['n']:>10}  {it['type']}\n")
    f.write(f"\n### نمونه ۳ history\n")
    for h in report["history_sample"]:
        f.write(f"  {h}\n")
    f.write(f"\n### نمونه ۵ quality issue\n")
    for q in report["quality_issue_sample"]:
        f.write(f"  {q}\n")

print(f"گزارش: {out}")
print(f"خلاصه: {txt}")
print(f"\nخلاصه سریع:")
print(f"  history total: {total}")
print(f"  unique instruments: {unique_inst} ({report['coverage_summary']['coverage_percent']}%)")
if "history_date_range" in report:
    print(f"  date range: {report['history_date_range']['min']} → {report['history_date_range']['max']}")
print(f"  quality_issues: {q_total}")
con.close()
