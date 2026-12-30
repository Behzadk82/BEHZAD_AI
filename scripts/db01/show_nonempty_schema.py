#!/usr/bin/env python3
import json
from pathlib import Path

REP = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db01_audit")
d = json.load(open(sorted(REP.glob("db01_audit_*.json"))[-1], encoding="utf-8"))
bm = json.load(open(sorted(REP.glob("db01_block_map_*.json"))[-1], encoding="utf-8"))

# نگاشت نام جدول → بلوک
table_block = {}
for block, items in bm["mapping"].items():
    for it in items:
        table_block[it["table"]] = block

for t in sorted(d["tables"]["non_empty"]):
    block = table_block.get(t, "?")
    print(f"\n### {block} :: {t}  ({d['counts'][t]} رکورد)")
    for c in d["columns"][t]:
        print(f"    {c['name']:<30} {c['type']:<15} notnull={c['notnull']} pk={c['pk']}")
    idx = d["indexes"].get(t, [])
    if idx:
        print("    INDEX:")
        for i in idx:
            print(f"      {i['name']} unique={i['unique']} cols={i['columns']}")
    fks = d["foreign_keys"].get(t, [])
    if fks:
        print("    FK:")
        for fk in fks:
            print(f"      {fk['from']} -> {fk['table']}.{fk['to']}")
