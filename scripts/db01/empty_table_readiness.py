#!/usr/bin/env python3
"""برای هر جدول خالی: نام، ستون‌ها، ایندکس، FK → تعیین آمادگی برای DB-02..DB-11."""
import json
from pathlib import Path

REP = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db01_audit")
d = json.load(open(sorted(REP.glob("db01_audit_*.json"))[-1], encoding="utf-8"))
bm = json.load(open(sorted(REP.glob("db01_block_map_*.json"))[-1], encoding="utf-8"))

table_block = {}
for block, items in bm["mapping"].items():
    for it in items:
        table_block[it["table"]] = block

print("=== جداول خالی: آمادگی برای دریافت داده ===")
for t in sorted(d["tables"]["empty"]):
    block = table_block.get(t, "?")
    ncols = len(d["columns"][t])
    nidx = len(d["indexes"].get(t, []))
    nfk = len(d["foreign_keys"].get(t, []))
    print(f"  {block:<25} {t:<40} cols={ncols:>2} idx={nidx} fk={nfk}")
