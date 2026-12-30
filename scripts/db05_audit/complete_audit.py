#!/usr/bin/env python3
"""ممیزی کامل: DB-05 quality + DB-02 misclassification + coverage — فقط‌خواندنی."""
import sqlite3, json
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db05_audit")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=60)
con.row_factory = sqlite3.Row
cur = con.cursor()

report = {"timestamp": TS}
lines = []
def P(s=""):
    print(s, flush=True)
    lines.append(s)

P(f"═══ COMPLETE AUDIT — {TS} ═══")

# ═══════════════ ۱. DAILY_BAR_FIELDS_INVALID root cause ═══════════════
P("\n【 ۱ 】 DAILY_BAR_FIELDS_INVALID — ریشه")
P("───────────────────────────────")

P("\nنمونه details_json (5 مورد):")
for r in cur.execute("SELECT details_json, field_name FROM market_data_quality_issues WHERE issue_code='DAILY_BAR_FIELDS_INVALID' LIMIT 5"):
    P(f"  field={r['field_name']}")
    P(f"    {r['details_json'][:300]}")

P("\nتوزیع field_name:")
for r in cur.execute("SELECT field_name, COUNT(*) as n FROM market_data_quality_issues WHERE issue_code='DAILY_BAR_FIELDS_INVALID' GROUP BY field_name ORDER BY n DESC"):
    P(f"  {r[1]:>10}  {r[0]}")

P("\nتوزیع severity:")
for r in cur.execute("SELECT severity, COUNT(*) as n FROM market_data_quality_issues WHERE issue_code='DAILY_BAR_FIELDS_INVALID' GROUP BY severity"):
    P(f"  {r[1]:>10}  {r[0]}")

# ═══════════════ ۲. NULL columns در history ═══════════════
P("\n【 ۲ 】 NULL status در market_history_records")
P("───────────────────────────────")

n_total = cur.execute("SELECT COUNT(*) FROM market_history_records").fetchone()[0]
n_vol   = cur.execute("SELECT COUNT(*) FROM market_history_records WHERE volume > 0").fetchone()[0]
P(f"\nکل رکورد: {n_total}  |  با volume>0: {n_vol} ({n_vol/n_total*100:.1f}%)")

hist_cols = ["last_price","price_unit","volume_unit","currency","source_calendar",
             "observation_time","adjustment_status","open_price","high_price",
             "low_price","close_price","previous_close","trade_count"]
P("\nبرای رکوردهای volume>0 (معاملات واقعی):")
for col in hist_cols:
    try:
        n_null = cur.execute(f'SELECT COUNT(*) FROM market_history_records WHERE volume>0 AND "{col}" IS NULL').fetchone()[0]
        n_zero = cur.execute(f'SELECT COUNT(*) FROM market_history_records WHERE volume>0 AND "{col}"=0').fetchone()[0]
        P(f"  {col:<20} NULL={n_null:>9} ({n_null/n_vol*100:>5.1f}%)  =0:{n_zero:>9}")
    except Exception as e:
        P(f"  {col:<20} ERROR: {e}")

# ═══════════════ ۳. Misclassification analysis ═══════════════
P("\n【 ۳ 】 Misclassification — مشتقه در سهام")
P("───────────────────────────────")

n_mis = cur.execute("""
    SELECT COUNT(*) FROM instrument_identity_registry r
    WHERE r.instrument_type='سهام'
      AND r.instrument_id IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
""").fetchone()[0]
P(f"\nمشتقه misclassified as سهام (دقیق): {n_mis}")

# توزیع کامل registry
P("\nتوزیع فعلی instrument_type در registry:")
for r in cur.execute("SELECT COALESCE(instrument_type,'NULL'), COUNT(*) FROM instrument_identity_registry GROUP BY instrument_type ORDER BY 2 DESC"):
    P(f"  {r[1]:>6}  {r[0]}")

# سهام واقعی
n_saham_real = cur.execute("""
    SELECT COUNT(*) FROM instrument_identity_registry r
    WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
      AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
""").fetchone()[0]
P(f"\nسهام واقعی (بعد از حذف misclassified): {n_saham_real}")

# توزیع سهام واقعی بر اساس subtype
P("\nتوزیع سهام واقعی (subtypes):")
for r in cur.execute("""
    SELECT r.instrument_type, COUNT(*) FROM instrument_identity_registry r
    WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
      AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
    GROUP BY r.instrument_type ORDER BY 2 DESC
"""):
    P(f"  {r[1]:>5}  {r[0]}")

# ═══════════════ ۴. پوشش سهام واقعی ═══════════════
P("\n【 ۴ 】 پوشش سهام واقعی (با طبقه‌بندی صحیح)")
P("───────────────────────────────")

q = """
    SELECT bucket, COUNT(*) as n FROM (
        SELECT h.instrument_id, COUNT(*) as c,
               CASE WHEN COUNT(*) < 100 THEN '<100'
                    WHEN COUNT(*) < 500 THEN '100-500'
                    WHEN COUNT(*) < 1000 THEN '500-1000'
                    ELSE '1000+' END as bucket
        FROM market_history_records h
        WHERE h.instrument_id IN (
            SELECT instrument_id FROM instrument_identity_registry
            WHERE (instrument_type='سهام' OR instrument_type LIKE 'سهام %')
              AND instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
        )
        GROUP BY h.instrument_id
    ) GROUP BY bucket ORDER BY
        CASE bucket WHEN '<100' THEN 1 WHEN '100-500' THEN 2 WHEN '500-1000' THEN 3 ELSE 4 END
"""
P("\nپوشش رکورد (بر اساس سهام واقعی):")
for r in cur.execute(q):
    P(f"  {r['bucket']:<12}  {r['n']} stocks")

P("\nپوشش سهام واقعی با volume>0 (فقط روزهای معامله‌شده):")
q = """
    SELECT bucket, COUNT(*) as n FROM (
        SELECT h.instrument_id, COUNT(*) as c,
               CASE WHEN COUNT(*) < 100 THEN '<100'
                    WHEN COUNT(*) < 500 THEN '100-500'
                    WHEN COUNT(*) < 1000 THEN '500-1000'
                    ELSE '1000+' END as bucket
        FROM market_history_records h
        WHERE h.volume > 0
          AND h.instrument_id IN (
            SELECT instrument_id FROM instrument_identity_registry
            WHERE (instrument_type='سهام' OR instrument_type LIKE 'سهام %')
              AND instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
        )
        GROUP BY h.instrument_id
    ) GROUP BY bucket ORDER BY
        CASE bucket WHEN '<100' THEN 1 WHEN '100-500' THEN 2 WHEN '500-1000' THEN 3 ELSE 4 END
"""
for r in cur.execute(q):
    P(f"  {r['bucket']:<12}  {r['n']} stocks")

# ═══════════════ ۵. سهام با پوشش کم — چه کسانی؟ ═══════════════
P("\n【 ۵ 】 سهام با کمترین پوشش (نزدیک به ۰ معامله)")
P("───────────────────────────────")

q = """
    SELECT i.symbol, i.instrument_id, r.instrument_type,
           COUNT(*) as total_rows,
           SUM(CASE WHEN h.volume>0 THEN 1 ELSE 0 END) as traded_days,
           MIN(h.source_date_raw) as first_date,
           MAX(h.source_date_raw) as last_date
    FROM instruments i
    INNER JOIN instrument_identity_registry r ON i.instrument_id = r.instrument_id
    LEFT JOIN market_history_records h ON i.instrument_id = h.instrument_id
    WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
      AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
    GROUP BY i.instrument_id
    HAVING traded_days < 30
    ORDER BY traded_days ASC
    LIMIT 30
"""
P("\nسهام با <30 روز معامله (کمترین):")
for r in cur.execute(q):
    P(f"  {r['symbol']:<15} {r['instrument_id']:<20} type={r['instrument_type']:<20} traded={r['traded_days']:>4} dates={r['first_date']}..{r['last_date']}")

# ═══════════════ ۶. instruments.instrument_type (ستون قدیمی) ═══════════════
P("\n【 ۶ 】 instruments.instrument_type (ستون قدیمی)")
P("───────────────────────────────")

P("\nتوزیع فعلی:")
for r in cur.execute("SELECT COALESCE(instrument_type,'NULL'), COUNT(*) FROM instruments GROUP BY instrument_type ORDER BY 2 DESC"):
    P(f"  {r[1]:>6}  {r[0]}")

# ═══════════════ ۷. اصلاحات لازم (پیش‌نویس SQL، اجرا نشده) ═══════════════
P("\n【 ۷ 】 اصلاحات پیشنهادی (فقط پیش‌نویس، اجرا نشده)")
P("───────────────────────────────")

fix_sql = []
fix_sql.append(("A", "تبدیل مشتقه‌های misclassified به سهام → مشتقه",
    f"-- {n_mis} ردیف\nUPDATE instrument_identity_registry SET instrument_type='مشتقه' WHERE instrument_type='سهام' AND instrument_id IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه');"))
fix_sql.append(("B", "کپی instrument_type از registry به instruments (همگام‌سازی)",
    "-- ستون قدیمی instruments.instrument_type = registry.instrument_type\nUPDATE instruments SET instrument_type = (SELECT instrument_type FROM instrument_identity_registry r WHERE r.instrument_id = instruments.instrument_id) WHERE instrument_type IS NULL;"))
fix_sql.append(("C", f"resolve کردن {4512043} DAILY_BAR_FIELDS_INVALID (پس از تأیید ریشه)",
    "-- پس از تأیید اینکه rule روی روزهای no-trade fire کرده:\n-- UPDATE market_data_quality_issues SET resolved_at=CURRENT_TIMESTAMP WHERE issue_code='DAILY_BAR_FIELDS_INVALID' AND record_id IN (SELECT history_id FROM market_history_records WHERE volume=0);"))

for code, desc, sql in fix_sql:
    P(f"\n[{code}] {desc}")
    P(f"  {sql}")

# ═══════════════ ۸. ذخیره گزارش ═══════════════
P(f"\n═══ END — {TS} ═══")

out_json = OUT / f"complete_audit_{TS}.json"
with open(out_json, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)

out_txt = OUT / f"complete_audit_{TS}.txt"
with open(out_txt, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

P(f"\nگزارش: {out_txt}")
con.close()
