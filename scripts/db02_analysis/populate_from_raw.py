#!/usr/bin/env python3
"""DB-02-B: پر کردن ستون‌های جدید از raw_json روی staging DB."""
import sqlite3, json, sys
from pathlib import Path
from datetime import datetime

STAGING_DB = Path("/storage/emulated/0/Download/BEHZAD_AI/database/staging_0034_20261219_082524.sqlite3")
if not STAGING_DB.exists():
    sys.exit(f"staging missing: {STAGING_DB}")

con = sqlite3.connect(str(STAGING_DB))
con.row_factory = sqlite3.Row
cur = con.cursor()

# ۱. پر کردن instruments از raw_json
print("=== filling instruments ===")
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
print(f"rows: {len(rows)}")

set_clause = ", ".join(f'"{c}" = ?' for c in updates)
sql = f"UPDATE instruments SET {set_clause} WHERE instrument_id = ?"

filled = 0
errors = 0
for r in rows:
    iid = r["instrument_id"]
    try:
        raw = json.loads(r["raw_json"])
        info = raw.get("_behzad_ai_instrument_info", raw)
        vals = [fn(info) for fn in updates.values()]
        cur.execute(sql, vals + [iid])
        filled += 1
    except Exception as e:
        errors += 1
        if errors <= 5:
            print(f"  ERROR {iid}: {e}")

con.commit()
print(f"instruments filled: {filled} (errors: {errors})")

# ۲. پر کردن instrument_type در instrument_identity_registry بر اساس flowTitle
print("\n=== filling registry instrument_type ===")
# سهام: flowTitle = بازار بورس/فرابورس/پایه (فقط سهم)
# مشتقه، ETF، اوراق، حق تقدم: بر اساس cgrValCotTitle
cur.execute("""
    UPDATE instrument_identity_registry
    SET instrument_type = 'سهام'
    WHERE instrument_id IN (
        SELECT instrument_id FROM instruments
        WHERE instrument_type_title IS NULL OR instrument_type_title = '-'''
    )
      AND instrument_type IS NULL
""")
print("registry سهام updated:", cur.rowcount)

# بهتر: نگاشت از instrument_type_title
type_map = [
    ("بازار ابزارهای مشتقه",       "مشتقه"),
    ("بازار عادی آتی",             "آتی"),
    ("بازار ابزارهاي نوين مالي فرابورس", "ابزار نوین مالی"),
    ("بازار اوراق بدهی",           "اوراق بدهی"),
    ("بازار صندوق هاي قابل معامله", "ETF"),
    ("بازار صندوق های قابل معامله","ETF"),
    ("صندوق های کالایی",           "صندوق کالایی"),
    ("بورس کالا",                  "بورس کالا"),
    ("بازار پایه زرد فرابورس",     "پایه زرد"),
    ("بازار پایه نارنجی فرابورس",  "پایه نارنجی"),
    ("بازار پایه قرمز فرابورس",    "پایه قرمز"),
    ("بازار نوآفرین - رشد",        "نوآورین رشد"),
    ("بازار نوآفرین - دانش بنیان", "نوآورین دانش‌بنیان"),
    ("بازار خرده فروشی بورس",      "خرده‌فروشی"),
    ("بازار اول (تابلوی اصلی) بورس", "سهام - تابلوی اصلی"),
    ("بازار اول (تابلوی فرعی) بورس", "سهام - تابلوی فرعی"),
    ("بازار دوم (تابلوی اصلی) بورس", "سهام - بازار دوم اصلی"),
    ("بازار دوم (تابلوی فرعی) بورس", "سهام - بازار دوم فرعی"),
    ("بازار اول فرابورس",          "سهام - فرابورس اول"),
    ("بازار دوم فرابورس",          "سهام - فرابورس دوم"),
]

for title, mapped in type_map:
    cur.execute("""
        UPDATE instrument_identity_registry
        SET instrument_type = ?
        WHERE instrument_id IN (
            SELECT instrument_id FROM instruments WHERE instrument_type_title = ?
        )
        AND (instrument_type IS NULL OR instrument_type != ?)
    """, (mapped, title, mapped))
    print(f"  {mapped:<25} ← {title}: {cur.rowcount}")

# مشتقه (2331 با -' که flowTitle = بازار مشتقه)
cur.execute("""
    UPDATE instrument_identity_registry
    SET instrument_type = 'مشتقه'
    WHERE instrument_id IN (
        SELECT instrument_id FROM instruments
        WHERE (instrument_type_title IS NULL OR instrument_type_title = '-''')
          AND flow_title = 'بازار مشتقه'
    )
    AND instrument_type IS NULL
""")
print(f"  مشتقه از flowTitle: {cur.rowcount}")

con.commit()

# ۳. تعیین exchange_code/country_code/currency_code
print("\n=== filling registry exchange/country/currency ===")
cur.execute("""
    UPDATE instrument_identity_registry
    SET country_code = 'IR',
        currency_code = 'IRR',
        exchange_code = CASE
            WHEN exchange_code IS NULL AND instrument_id IN (
                SELECT instrument_id FROM instruments WHERE flow_title = 'بازار بورس'
            ) THEN 'TSE'
            WHEN exchange_code IS NULL AND instrument_id IN (
                SELECT instrument_id FROM instruments WHERE flow_title LIKE '%فرابورس%'
            ) THEN 'IFB'
            WHEN exchange_code IS NULL AND instrument_id IN (
                SELECT instrument_id FROM instruments WHERE flow_title = 'بازار مشتقه'
            ) THEN 'TSE_DERIV'
            ELSE exchange_code
        END
    WHERE country_code IS NULL OR currency_code IS NULL OR exchange_code IS NULL
""")
print("registry exchange/country/currency updated:", cur.rowcount)

# ۴. صنعت‌ها به industry_classifications
print("\n=== filling industry_classifications ===")
cur.execute("""
    INSERT OR IGNORE INTO industry_classifications (industry_code, industry_name, source_id)
    SELECT DISTINCT
        COALESCE(sector_code, sector_name) AS code,
        COALESCE(sector_name, sector_code) AS name,
        'tsetmc_cdn_unofficial'
    FROM instruments
    WHERE sector_name IS NOT NULL
""")
print("industry_classifications inserted:", cur.rowcount)

con.commit()

# ۵. گزارش
print("\n=== verification ===")
for col in ["flow", "sector_code", "instrument_type_code", "y_val", "shares_outstanding", "eps_value"]:
    n = cur.execute(f'SELECT COUNT(*) FROM instruments WHERE "{col}" IS NOT NULL').fetchone()[0]
    print(f"  instruments.{col} not-null: {n}")

print("\nregistry distribution:")
for r in cur.execute("SELECT instrument_type, COUNT(*) FROM instrument_identity_registry GROUP BY instrument_type ORDER BY COUNT(*) DESC LIMIT 15"):
    print(f"  {r[1]:>5}  {r[0]}")

print("\nexchange_code distribution:")
for r in cur.execute("SELECT exchange_code, COUNT(*) FROM instrument_identity_registry GROUP BY exchange_code ORDER BY COUNT(*) DESC"):
    print(f"  {r[1]:>5}  {r[0]}")

print("\nindustry_classifications:", cur.execute("SELECT COUNT(*) FROM industry_classifications").fetchone()[0])

print("\nintegrity_check:", cur.execute("PRAGMA integrity_check").fetchone()[0])
con.close()
print(f"\nstaging DB updated: {STAGING_DB}")
print("دیتابیس اصلی دست‌نخورده.")
