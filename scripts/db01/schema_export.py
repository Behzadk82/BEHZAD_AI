#!/usr/bin/env python3
import sqlite3
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db01_audit")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=30)
rows = con.execute(
    "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type, name"
).fetchall()

out_path = OUT / f"db01_schema_{TS}.sql"
with open(out_path, "w", encoding="utf-8") as f:
    for typ, name, sql in rows:
        f.write(f"-- {typ}: {name}\n{sql};\n\n")
print(f"Schema exported: {out_path} ({len(rows)} objects)")
con.close()
