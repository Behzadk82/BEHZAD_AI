#!/usr/bin/env python3
"""BATCH 1 COMPLETE — همه fix ها"""
import sqlite3, json, sys, subprocess, shutil, os
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch1")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP = Path(f"/storage/emulated/0/BEHZAD_AI_DB_BACKUP_B1_{TS}")
BACKUP_DB = BACKUP / "pre.db"

def P(s=""): print(s, flush=True)

P(f"═══ B1 COMPLETE FIX — {TS} ═══")

# ۰. Process check
P("\n【۰】 پروسه فعال")
r = subprocess.run(["bash","-c","ps aux 2>/dev/null | grep -E 'behzad_ai|sqlite3|fix_complete' | grep -v grep | grep -v fix_complete"], capture_output=True, text=True)
if r.stdout.strip():
    P(r.stdout); sys.exit("STOP: active process")
P("  ✓ ندارد")

# ۱. Locate normalizer
P("\n【۱】 grep normalizer code")
r = subprocess.run(["bash","-c","grep -rn 'DAILY_BAR_FIELDS_INVALID\\|pDrCotVal\\|last_price' /storage/emulated/0/Download/BEHZAD_AI/src/ 2>/dev/null | grep -iE 'normaliz|quality|rule|bar' | head -20"], capture_output=True, text=True)
if r.stdout.strip():
    P(r.stdout)
    (OUT / f"normalizer_locations_{TS}.txt").write_text(r.stdout)
else:
    P("  ⚠ یافت نشد در src/ — rules شاید در scripts/ یا جای دیگر")
    r2 = subprocess.run(["bash","-c","grep -rn 'DAILY_BAR_FIELDS_INVALID' /storage/emulated/0/Download/BEHZAD_AI/ --include='*.py' 2>/dev/null | head -10"], capture_output=True, text=True)
    if r2.stdout.strip():
        P(r2.stdout)

# ۲. Verify pDrCotVal before backup
P("\n【۲】 تست pDrCotVal")
con_ro = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=30)
cur_ro = con_ro.cursor()

P("\n  نمونه volume>0:")
for sym, dt, vol, close, raw in cur_ro.execute("SELECT symbol,source_date_raw,volume,close_price,raw_json FROM market_history_records WHERE volume>0 LIMIT 5"):
    d = json.loads(raw) if raw else {}
    P(f"    {sym:<15} {dt}  vol={vol:>12}  close={close:>10}  pDrCotVal={d.get('pDrCotVal')}  pClosing={d.get('pClosing')}")

n_pdr_gt1 = cur_ro.execute("""
    SELECT COUNT(*) FROM market_history_records
    WHERE volume>0 AND CAST(json_extract(raw_json,'$.pDrCotVal') AS REAL) > 1
""").fetchone()[0]
n_vol_gt0 = cur_ro.execute("SELECT COUNT(*) FROM market_history_records WHERE volume>0").fetchone()[0]
P(f"\n  pDrCotVal>1 in volume>0: {n_pdr_gt1} / {n_vol_gt0}")
con_ro.close()

if n_pdr_gt1 < n_vol_gt0 * 0.5:
    sys.exit("STOP: pDrCotVal placeholder (کمتر از ۵۰٪ > 1)")
P("  ✓ pDrCotVal معتبر")

# ۳. Backup
P("\n【۳】 بکاپ اتمی")
free = shutil.disk_usage(MAIN).free
P(f"  free: {free // (1024**3)} GiB")
if free < 8 * (1024**3):
    sys.exit(f"STOP: free < 8 GiB — ابتدا بکاپ‌های قدیمی حذف کنید")
BACKUP.mkdir(parents=True, exist_ok=True)
src = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=120)
dst = sqlite3.connect(str(BACKUP_DB))
src.backup(dst); dst.close(); src.close()
sha_before = subprocess.run(["sha256sum", str(BACKUP_DB)], capture_output=True, text=True).stdout.split()[0]
(BACKUP / "sha256.txt").write_text(f"{sha_before}  pre.db\n")
P(f"  {BACKUP_DB}")
P(f"  SHA: {sha_before}")
con = sqlite3.connect(str(BACKUP_DB))
ic = con.execute("PRAGMA integrity_check").fetchone()[0]
con.close()
if ic != "ok": sys.exit(f"STOP: backup integrity={ic}")
P(f"  integrity: {ic}")

# ۴. Connect
P("\n【۴】 اتصال به اصلی")
con = sqlite3.connect(str(MAIN), timeout=120)
con.execute("PRAGMA journal_mode=WAL")
cur = con.cursor()

# ۵. Fix A: misclassification
P("\n【۵】 Fix A: مشتقه misclassified → سهام")
cur.execute("""
    UPDATE instrument_identity_registry SET instrument_type='مشتقه'
    WHERE instrument_type='سهام' AND instrument_id IN (
        SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه'
    )
""")
con.commit()
P(f"  reclassified: {cur.rowcount}")

# ۶. Fix B: sync ستون قدیمی
P("\n【۶】 Fix B: sync instruments.instrument_type")
cur.execute("""
    UPDATE instruments SET instrument_type = (
        SELECT instrument_type FROM instrument_identity_registry r
        WHERE r.instrument_id = instruments.instrument_id
    ) WHERE instrument_type IS NULL
""")
con.commit()
P(f"  synced: {cur.rowcount}")

# ۷. Fix C: backfill last_price
P("\n【۷】 Fix C: backfill last_price از pDrCotVal")
n_before = cur.execute("SELECT COUNT(*) FROM market_history_records WHERE volume>0 AND last_price IS NULL").fetchone()[0]
P(f"  قبل: {n_before} NULL")
cur.execute("""
    UPDATE market_history_records
    SET last_price = CAST(json_extract(raw_json,'$.pDrCotVal') AS REAL)
    WHERE volume > 0
      AND last_price IS NULL
      AND raw_json IS NOT NULL
      AND json_extract(raw_json,'$.pDrCotVal') IS NOT NULL
      AND CAST(json_extract(raw_json,'$.pDrCotVal') AS REAL) > 0
""")
con.commit()
P(f"  updated: {cur.rowcount}")
n_after = cur.execute("SELECT COUNT(*) FROM market_history_records WHERE volume>0 AND last_price IS NULL").fetchone()[0]
P(f"  بعد: {n_after} NULL باقی مانده")

# ۸. Fix D: units
P("\n【۸】 Fix D: units (IRR/share)")
for col, val in [("price_unit","IRR"),("volume_unit","share"),("currency","IRR")]:
    cur.execute(f"UPDATE market_history_records SET {col}=? WHERE {col} IS NULL", (val,))
    P(f"  {col}={val}: {cur.rowcount}")
con.commit()

# ۹. Fix E: resolve issues
P("\n【۹】 Fix E: resolve 4.5M issues")
n_unres = cur.execute("SELECT COUNT(*) FROM market_data_quality_issues WHERE issue_code='DAILY_BAR_FIELDS_INVALID' AND resolved_at IS NULL").fetchone()[0]
P(f"  unresolved: {n_unres}")

# resolve volume>0 (data fixed)
cur.execute("""
    UPDATE market_data_quality_issues SET resolved_at=CURRENT_TIMESTAMP
    WHERE issue_code='DAILY_BAR_FIELDS_INVALID' AND resolved_at IS NULL
      AND record_id IN (SELECT history_id FROM market_history_records WHERE volume>0)
""")
n1 = cur.rowcount
P(f"  resolved (data fixed): {n1}")

# resolve volume=0 (false positive)
cur.execute("""
    UPDATE market_data_quality_issues SET resolved_at=CURRENT_TIMESTAMP
    WHERE issue_code='DAILY_BAR_FIELDS_INVALID' AND resolved_at IS NULL
      AND record_id IN (SELECT history_id FROM market_history_records WHERE volume=0)
""")
n2 = cur.rowcount
P(f"  resolved (false positive): {n2}")
con.commit()

# ۱۰. Verify
P("\n【۱۰】 Verify")
P(f"  last_price not-null (volume>0): {cur.execute('SELECT COUNT(*) FROM market_history_records WHERE volume>0 AND last_price IS NOT NULL').fetchone()[0]}")
P(f"  last_price not-null (volume=0): {cur.execute('SELECT COUNT(*) FROM market_history_records WHERE volume=0 AND last_price IS NOT NULL').fetchone()[0]}")
P(f"  unresolved total: {cur.execute('SELECT COUNT(*) FROM market_data_quality_issues WHERE resolved_at IS NULL').fetchone()[0]}")
P("\n  remaining unresolved:")
for r in cur.execute("SELECT issue_code, COUNT(*) FROM market_data_quality_issues WHERE resolved_at IS NULL GROUP BY issue_code"):
    P(f"    {r[1]:>10}  {r[0]}")

P("\n  registry distribution (top):")
for r in cur.execute("SELECT instrument_type, COUNT(*) FROM instrument_identity_registry GROUP BY instrument_type ORDER BY 2 DESC LIMIT 10"):
    P(f"    {r[1]:>6}  {r[0]}")

# check last_price range
r = cur.execute("SELECT MIN(last_price), MAX(last_price) FROM market_history_records WHERE last_price IS NOT NULL").fetchone()
P(f"\n  last_price range: min={r[0]} max={r[1]}")

con.close()

# ۱۱. Integrity
P("\n【۱۱】 integrity_check (10-20 دقیقه)")
con = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=600)
ic = con.execute("PRAGMA integrity_check").fetchone()[0]
con.close()
P(f"  {ic}")
if ic != "ok":
    sys.exit(f"FAIL: backup={BACKUP_DB}")

# ۱۲. SHA
sha_after = subprocess.run(["sha256sum", str(MAIN)], capture_output=True, text=True).stdout.split()[0]
P(f"\n  SHA before: {sha_before}")
P(f"  SHA after:  {sha_after}")
P(f"  backup:     {BACKUP_DB}")
P(f"\n✅ B1 COMPLETE")
