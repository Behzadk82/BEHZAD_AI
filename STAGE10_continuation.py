#!/usr/bin/env python3
"""Stage 10 continuation — D22 + JSON + final report"""
import sqlite3, json
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/stage10")
OUT.mkdir(parents=True, exist_ok=True)
ts_now = datetime.now().isoformat()

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
cur = con.cursor()

# §1 Create data_group_status if missing
has_dgs = cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='data_group_status'").fetchone()
if not has_dgs:
    cur.execute("""CREATE TABLE data_group_status (
        group_id TEXT PRIMARY KEY, group_name TEXT, primary_source TEXT,
        status TEXT, record_count INTEGER, coverage_pct REAL,
        last_checked TEXT, evidence TEXT, awaiting_reason TEXT)""")
    cur.execute("INSERT OR IGNORE INTO data_group_status (group_id, group_name, status, awaiting_reason) VALUES (?, ?, ?, ?)",
                ("D22", "ریزساختار بازار", "pending", ""))
    con.commit()
    print("data_group_status created")

# §2 D22 update
cur.execute("""UPDATE data_group_status
    SET status='BLOCKED',
        awaiting_reason='DOM/T&S/Footprint require real L2/L5 order book — not publicly available',
        evidence='clienttype_real_pct (1827), intraday_vwap (4), up_volume_ratio (1039), proxies labeled',
        last_checked=?
    WHERE group_id='D22'""", (ts_now,))
con.commit()
print("D22 -> BLOCKED")

# §3 Distribution
print("\nDistribution:")
for r in cur.execute("SELECT calc_type, quality_status, COUNT(*) FROM microstructure_calculation_runs GROUP BY calc_type, quality_status ORDER BY calc_type, quality_status"):
    print(f"  {r[0]:<30} {r[1]:<18} {r[2]:>5}")

# §4 JSON export
jdir = OUT / "dashboards"
jdir.mkdir(exist_ok=True)
def dump(sql, fn):
    rows = [dict(r) for r in cur.execute(sql).fetchall()]
    (jdir / fn).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
    return len(rows)

n1 = dump("SELECT * FROM microstructure_calculation_runs WHERE calc_type='clienttype_real_pct' ORDER BY value DESC LIMIT 100", "01_clienttype_real.json")
n2 = dump("SELECT * FROM microstructure_calculation_runs WHERE calc_type='up_volume_ratio' ORDER BY value DESC LIMIT 100", "02_up_volume_ratio.json")
n3 = dump("SELECT * FROM microstructure_calculation_runs WHERE calc_type='intraday_vwap'", "03_intraday_vwap.json")
n4 = dump("SELECT * FROM microstructure_calculation_runs WHERE quality_status='awaiting_source'", "04_awaiting_source.json")
print(f"\nJSON: {n1} clienttype, {n2} up_vol, {n3} vwap, {n4} awaiting")

# §5 Final
n_total = cur.execute("SELECT COUNT(*) FROM microstructure_calculation_runs").fetchone()[0]
n_completed = cur.execute("SELECT COUNT(*) FROM microstructure_calculation_runs WHERE quality_status='completed'").fetchone()[0]
n_proxy = cur.execute("SELECT COUNT(*) FROM microstructure_calculation_runs WHERE quality_status='proxy'").fetchone()[0]
n_awaiting = cur.execute("SELECT COUNT(*) FROM microstructure_calculation_runs WHERE quality_status='awaiting_source'").fetchone()[0]

print(f"\n{'='*60}")
print("STAGE 10 — FINAL")
print(f"{'='*60}")
print(f"  total: {n_total}")
print(f"  completed (REAL): {n_completed}")
print(f"  proxy: {n_proxy}")
print(f"  awaiting_source: {n_awaiting}")
print("  D22: BLOCKED")
print("\n✅ STAGE 10 COMPLETE")

con.close()
