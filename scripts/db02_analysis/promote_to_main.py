#!/usr/bin/env python3
"""DB-02-A + B: انتقال کامل به دیتابیس اصلی با بکاپ و rollback."""
import sqlite3, json, sys, os, subprocess, shutil
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
MIG  = Path("/storage/emulated/0/Download/BEHZAD_AI/database/schema_pending/0034_db02_instrument_extraction.sql")
BACKUP_DIR = Path(f"/storage/emulated/0/BEHZAD_AI_DB_BACKUP_0034_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
BACKUP_DB = BACKUP_DIR / "behzad_ai_pre_0034.db"
SCHEMA_DIR = Path("/storage/emulated/0/Download/BEHZAD_AI/database/schema")
SCHEMA_DEST = SCHEMA_DIR / "0034_db02_instrument_extraction.sql"

def step(msg): print(f"\n>>> {msg}", flush=True)

# ۰. بررسی پروسه‌های فعال
step("۰. بررسی پروسه فعال روی دیتابیس")
res = subprocess.run(["bash", "-c", "ps aux 2>/dev/null | grep -E 'behzad_ai|sqlite3' | grep -v grep | grep -v promote_to_main"], capture_output=True, text=True)
if res.stdout.strip():
    print("پروسه فعال:")
    print(res.stdout)
    sys.exit("STOP: پروسه فعال وجود دارد. ابتدا متوقف کنید.")
print("پروسه فعال: ندارد")

# ۱. بکاپ اتمی
step("۱. بکاپ اتمی از دیتابیس اصلی")
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
src = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=120)
dst = sqlite3.connect(str(BACKUP_DB))
src.backup(dst)
dst.close()
src.close()
print(f"  backup: {BACKUP_DB}")
print(f"  size:   {BACKUP_DB.stat().st_size} bytes")

# SHA
step("۲. محاسبه SHA-256 بکاپ")
res = subprocess.run(["sha256sum", str(BACKUP_DB)], capture_output=True, text=True)
backup_sha = res.stdout.split()[0]
(BACKUP_DIR / "sha256.txt").write_text(res.stdout)
print(f"  backup SHA: {backup_sha}")

res = subprocess.run(["sha256sum", str(MAIN)], capture_output=True, text=True)
main_sha_before = res.stdout.split()[0]
print(f"  main SHA:   {main_sha_before}")

# ۳. اعتبارسنجی بکاپ
step("۳. اعتبارسنجی بکاپ")
con = sqlite3.connect(str(BACKUP_DB))
ic = con.execute("PRAGMA integrity_check").fetchone()[0]
con.close()
print(f"  backup integrity: {ic}")
if ic != "ok":
    sys.exit("STOP: بکاپ نامعتبر است.")

# ۴. اعمال migration روی اصلی
step("۴. اعمال migration 0034 روی دیتابیس اصلی")
con = sqlite3.connect(str(MAIN), timeout=120)
con.execute("PRAGMA journal_mode=WAL")
try:
    con.executescript(MIG.read_text(encoding="utf-8"))
    con.commit()
    print("  migration OK")
except Exception as e:
    con.rollback()
    con.close()
    sys.exit(f"FAIL: migration failed: {e}\nبکاپ: {BACKUP_DB}")

# ۵. Populate از raw_json
step("۵. پر کردن ستون‌ها از raw_json")
cur = con.cursor()
updates = {
    "flow":                        lambda d: d.get("flow"),
    "flow_title":                  lambda d: d.get("flowTitle"),
    "sector_code":                 lambda d: (d.get("sector") or {}).get("cSecVal") if isinstance(d.get("sector"), dict) else None,
    "sector_name":                 lambda d: (d.get("sector") or {}).get("lSecVal") if isinstance(d.get("sector"), dict) else None,
    "instrument_type_code":        lambda d: d.get("cgrValCot"),
    "instrument_type_title":       lambda d: d.get("cgrValCotTitle"),
    "y_val":                       lambda d: d.get("yVal"),
    "instrument_international_id": lambda d: d.get("instrumentID"),
    "contract_size":               lambda d: d.get("contractSize"),
    "base_volume":                 lambda d: d.get("baseVol"),
    "shares_outstanding":          lambda d: d.get("zTitad"),
    "eps_value":                   lambda d: (d.get("eps") or {}).get("epsValue") if isinstance(d.get("eps"), dict) else None,
    "estimated_eps":               lambda d: (d.get("eps") or {}).get("estimatedEPS") if isinstance(d.get("eps"), dict) else None,
    "sector_pe":                   lambda d: (d.get("eps") or {}).get("sectorPE") if isinstance(d.get("eps"), dict) else None,
    "fara_desc":                   lambda d: d.get("faraDesc"),
    "under_supervision":           lambda d: d.get("underSupervision"),
    "top_instrument":              lambda d: d.get("topInst"),
    "etf_issued_unit":             lambda d: d.get("etfIssuedUnit"),
    "nav":                         lambda d: d.get("nav"),
    "last_date":                   lambda d: d.get("lastDate"),
    "max_week":                    lambda d: d.get("maxWeek"),
    "min_week":                    lambda d: d.get("minWeek"),
    "max_year":                    lambda d: d.get("maxYear"),
    "min_year":                    lambda d: d.get("minYear"),
    "q_tot_tran_5j_avg":           lambda d: d.get("qTotTran5JAvg"),
}
rows = cur.execute("SELECT instrument_id, raw_json FROM instruments WHERE raw_json IS NOT NULL").fetchall()
set_clause = ", ".join(f'"{c}" = ?' for c in updates)
sql = f"UPDATE instruments SET {set_clause} WHERE instrument_id = ?"
for iid, raw in rows:
    info = json.loads(raw).get("_behzad_ai_instrument_info", json.loads(raw))
    cur.execute(sql, [fn(info) for fn in updates.values()] + [iid])
con.commit()
print(f"  instruments filled: {len(rows)}")

# ۶. Registry instrument_type
step("۶. پر کردن registry")
cur.execute("UPDATE instrument_identity_registry SET instrument_type='سهام' WHERE instrument_type IS NULL")
print(f"  سهام (پیش‌فرض): {cur.rowcount}")

type_map = [
    ("بازار ابزارهای مشتقه", "مشتقه"),
    ("بازار عادی آتی", "آتی"),
    ("بازار ابزارهاي نوين مالي فرابورس", "ابزار نوین مالی"),
    ("بازار اوراق بدهی", "اوراق بدهی"),
    ("بازار صندوق هاي قابل معامله", "ETF"),
    ("بازار صندوق های قابل معامله", "ETF"),
    ("صندوق های کالایی", "صندوق کالایی"),
    ("بورس کالا", "بورس کالا"),
    ("بازار پایه زرد فرابورس", "پایه زرد"),
    ("بازار پایه نارنجی فرابورس", "پایه نارنجی"),
    ("بازار پایه قرمز فرابورس", "پایه قرمز"),
    ("بازار نوآفرین - رشد", "نوآورین رشد"),
    ("بازار نوآفرین - دانش بنیان", "نوآورین دانش‌بنیان"),
    ("بازار خرده فروشی بورس", "خرده‌فروشی"),
    ("بازار اول (تابلوی اصلی) بورس", "سهام - تابلوی اصلی"),
    ("بازار اول (تابلوی فرعی) بورس", "سهام - تابلوی فرعی"),
    ("بازار دوم (تابلوی اصلی) بورس", "سهام - بازار دوم اصلی"),
    ("بازار دوم (تابلوی فرعی) بورس", "سهام - بازار دوم فرعی"),
    ("بازار اول فرابورس", "سهام - فرابورس اول"),
    ("بازار دوم فرابورس", "سهام - فرابورس دوم"),
]
for title, mapped in type_map:
    cur.execute("""
        UPDATE instrument_identity_registry SET instrument_type=?
        WHERE instrument_id IN (SELECT instrument_id FROM instruments WHERE instrument_type_title=?)
          AND instrument_type != ?
    """, (mapped, title, mapped))
con.commit()

cur.execute("""
    UPDATE instrument_identity_registry
    SET country_code='IR', currency_code='IRR',
        exchange_code = CASE
            WHEN exchange_code IS NULL AND instrument_id IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار بورس') THEN 'TSE'
            WHEN exchange_code IS NULL AND instrument_id IN (SELECT instrument_id FROM instruments WHERE flow_title LIKE '%فرابورس%') THEN 'IFB'
            WHEN exchange_code IS NULL AND instrument_id IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه') THEN 'TSE_DERIV'
            ELSE exchange_code END
    WHERE country_code IS NULL OR currency_code IS NULL OR exchange_code IS NULL
""")
con.commit()
print(f"  exchange/country/currency: {cur.rowcount}")

# ۷. صنایع
step("۷. پر کردن industry_classifications")
cur.execute("""
    INSERT OR IGNORE INTO industry_classifications (industry_code, industry_name, source_id)
    SELECT DISTINCT COALESCE(sector_code, sector_name), COALESCE(sector_name, sector_code), 'tsetmc_cdn_unofficial'
    FROM instruments WHERE sector_name IS NOT NULL
""")
con.commit()
print(f"  صنایع: {cur.rowcount}")

# ۸. کپی migration به schema/ برای مهاجرت‌های آینده
step("۸. کپی migration به schema/")
SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy(MIG, SCHEMA_DEST)
print(f"  schema: {SCHEMA_DEST}")

# ۹. تأیید نهایی
step("۹. تأیید نهایی")
print(f"  instruments not-null flow: {cur.execute('SELECT COUNT(*) FROM instruments WHERE flow IS NOT NULL').fetchone()[0]}")
print(f"  instruments not-null sector: {cur.execute('SELECT COUNT(*) FROM instruments WHERE sector_name IS NOT NULL').fetchone()[0]}")
print(f"  registry instrument_type: {cur.execute('SELECT COUNT(*) FROM instrument_identity_registry WHERE instrument_type IS NOT NULL').fetchone()[0]}")
print(f"  industry_classifications: {cur.execute('SELECT COUNT(*) FROM industry_classifications').fetchone()[0]}")
print("  توزیع exchange_code:")
for r in cur.execute("SELECT exchange_code, COUNT(*) FROM instrument_identity_registry GROUP BY exchange_code ORDER BY COUNT(*) DESC"):
    print(f"    {r[1]:>5}  {r[0]}")
con.commit()
con.close()

# ۱۰. integrity_check
step("۱۰. integrity_check نهایی (ممکن است ۱۰-۲۰ دقیقه طول بکشد)")
con = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=600)
ic = con.execute("PRAGMA integrity_check").fetchone()[0]
con.close()
print(f"  integrity: {ic}")
if ic != "ok":
    sys.exit(f"FAIL: integrity_check={ic}\nبکاپ برای بازگشت: {BACKUP_DB}")

# ۱۱. SHA نهایی
step("۱۱. SHA نهایی")
res = subprocess.run(["sha256sum", str(MAIN)], capture_output=True, text=True)
main_sha_after = res.stdout.split()[0]
print(f"  main SHA before: {main_sha_before}")
print(f"  main SHA after:  {main_sha_after}")
print(f"  backup:          {backup_sha}")
print(f"  backup path:     {BACKUP_DB}")
print("\n✅ DB-02 کامل شد.")
print(f"   backup:  {BACKUP_DB}")
print(f"   sha256:  {BACKUP_DIR / 'sha256.txt'}")
