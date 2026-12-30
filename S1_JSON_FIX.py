#!/usr/bin/env python3
import sqlite3, json
from pathlib import Path
DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/D01_D24/D01_D24_status.json")
OUT.parent.mkdir(parents=True, exist_ok=True)
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
cur = con.cursor()
rows = [dict(r) for r in cur.execute("SELECT * FROM data_group_status ORDER BY group_id")]
OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(f"✓ wrote {len(rows)} groups to {OUT}")
print(f"✓ JSON size: {OUT.stat().st_size} bytes")
con.close()
