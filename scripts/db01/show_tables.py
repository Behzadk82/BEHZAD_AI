#!/usr/bin/env python3
import json, sys
from pathlib import Path

REP = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db01_audit")
f = sorted(REP.glob("db01_audit_*.json"))[-1]
d = json.load(open(f, encoding="utf-8"))

print("=== جداول پر (بر اساس تعداد رکورد) ===")
items = [(t, d["counts"][t]) for t in d["tables"]["non_empty"]]
for t, c in sorted(items, key=lambda x: x[1], reverse=True):
    print(f"{c:>10}  {t}")

print("\n=== جداول خالی (۵۳) ===")
for t in d["tables"]["empty"]:
    print(f"  {t}")

print("\n=== UNCLASSIFIED (نیازمند بازبینی) ===")
for t in d["tables"]["by_prefix"].keys():
    pass
for t, n in d["counts"].items():
    pass

# UNCLASSIFIED از block map
bm_file = sorted(REP.glob("db01_block_map_*.json"))[-1]
bm = json.load(open(bm_file, encoding="utf-8"))
for t in bm["mapping"].get("UNCLASSIFIED", []):
    print(f"  {t['rows']:>10}  {t['table']}")
