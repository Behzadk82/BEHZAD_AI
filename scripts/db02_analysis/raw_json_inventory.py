#!/usr/bin/env python3
import sqlite3, json
from collections import Counter

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
cur = con.cursor()

fields_seen = Counter()
cgr_titles = Counter()
flow_titles = Counter()
sector_names = Counter()
y_val = Counter()
null_raw = 0
parse_err = 0

for (raw,) in cur.execute("SELECT raw_json FROM instruments"):
    if not raw:
        null_raw += 1
        continue
    try:
        d = json.loads(raw)
    except Exception:
        parse_err += 1
        continue
    info = d.get("_behzad_ai_instrument_info", d)
    for k in info:
        fields_seen[k] += 1
    if info.get("cgrValCotTitle"): cgr_titles[info["cgrValCotTitle"]] += 1
    if info.get("flowTitle"): flow_titles[info["flowTitle"]] += 1
    if info.get("yVal"): y_val[info["yVal"]] += 1
    s = info.get("sector")
    if isinstance(s, dict) and s.get("lSecVal"):
        sector_names[s["lSecVal"]] += 1

print(f"null_raw={null_raw}  parse_err={parse_err}")
print("\n=== فیلدهای raw_json (30 مورد پرکاربرد) ===")
for k, v in fields_seen.most_common(30):
    print(f"  {v:>5}  {k}")
print("\n=== cgrValCotTitle (نوع ورقه) ===")
for k, v in cgr_titles.most_common(20):
    print(f"  {v:>5}  {k}")
print("\n=== flowTitle ===")
for k, v in flow_titles.most_common(15):
    print(f"  {v:>5}  {k}")
print("\n=== yVal ===")
for k, v in y_val.most_common(15):
    print(f"  {v:>5}  {k}")
print(f"\n=== صنایع متمایز: {len(sector_names)} ===")
for k, v in sector_names.most_common(15):
    print(f"  {v:>5}  {k}")
con.close()
