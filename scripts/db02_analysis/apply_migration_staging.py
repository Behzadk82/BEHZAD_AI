#!/usr/bin/env python3
"""اعمال migration روی کپی staging — دیتابیس اصلی دست‌نخورده."""
import sqlite3, sys
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
MIG = Path("/storage/emulated/0/Download/BEHZAD_AI/database/schema_pending/0034_db02_instrument_extraction.sql")
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
STAGING_DB = Path(f"/storage/emulated/0/Download/BEHZAD_AI/database/staging_0034_{TS}.sqlite3")

if not MIG.exists():
    sys.exit(f"migration missing: {MIG}")

print(f"source:  {MAIN}")
print(f"migration: {MIG}")
print(f"staging: {STAGING_DB}")

# ۱. کپی snapshot از DB اصلی به staging
src = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=60)
dst = sqlite3.connect(str(STAGING_DB))
src.backup(dst)
dst.close()
src.close()
print("backup to staging done")

# ۲. اعمال migration روی staging
print(f"applying migration...")
con = sqlite3.connect(str(STAGING_DB))
try:
    con.executescript(MIG.read_text(encoding="utf-8"))
    con.commit()
    print("migration OK")
except Exception as e:
    con.rollback()
    con.close()
    STAGING_DB.unlink(missing_ok=True)
    sys.exit(f"migration failed: {e}")

# ۳. تأیید
print("integrity_check:", con.execute("PRAGMA integrity_check").fetchone()[0])
new_tables = [r[0] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('instrument_identity_history','industry_classifications')"
).fetchall()]
print("new tables:", new_tables)
print("instruments columns (last 8):")
for r in con.execute("PRAGMA table_info(instruments)").fetchall()[-8:]:
    print(f"  {r[1]:<32} {r[2]}")
print("registry columns (last 5):")
for r in con.execute("PRAGMA table_info(instrument_identity_registry)").fetchall()[-5:]:
    print(f"  {r[1]:<32} {r[2]}")
con.close()
print(f"\nstaging DB: {STAGING_DB}")
print("دیتابیس اصلی دست‌نخورده باقی مانده.")
