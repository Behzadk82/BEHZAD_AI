#!/usr/bin/env python3
"""تأیید: DAILY_BAR_FIELDS_INVALID = روزهای no-trade؟ + تحلیل <100."""
import sqlite3, json
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=60)
con.row_factory = sqlite3.Row
cur = con.cursor()

# ۱. تأیید: چند history رکورد last=false دارند؟
print("=== ۱. تأیید فرضیه DAILY_BAR_FIELDS_INVALID ===")
sample_n = 10000
total_sampled = 0
last_false = 0
last_true = 0
last_missing = 0
for (raw,) in cur.execute(f"SELECT raw_json FROM market_history_records LIMIT {sample_n}"):
    total_sampled += 1
    try:
        d = json.loads(raw)
        last = d.get("last")
        if last is True: last_true += 1
        elif last is False: last_false += 1
        else: last_missing += 1
    except: pass

print(f"  نمونه {total_sampled}: last=False {last_false} | last=True {last_true} | missing {last_missing}")
print(f"  درصد last=False: {last_false/total_sampled*100:.1f}%")

# ۲. حجم issue نسبت به کل history
q_count = cur.execute("SELECT COUNT(*) FROM market_data_quality_issues WHERE issue_code='DAILY_BAR_FIELDS_INVALID'").fetchone()[0]
h_count = cur.execute("SELECT COUNT(*) FROM market_history_records").fetchone()[0]
print(f"\n  DAILY_BAR_FIELDS_INVALID: {q_count}")
print(f"  history total: {h_count}")
print(f"  نسبت: {q_count/h_count*100:.2f}%")

# ۳. توزیع کیفیت رکوردهای history (quality_status)
print("\n=== ۳. کیفیت history ===")
for r in cur.execute("SELECT quality_status, COUNT(*) FROM market_history_records GROUP BY quality_status ORDER BY COUNT(*) DESC"):
    print(f"  {r[1]:>10}  {r[0]}")

# ۴. جدول‌های دیگر — چقدر issue هنوز unresolved؟
print("\n=== ۴. وضعیت resolve issue ===")
for r in cur.execute("SELECT issue_code, COUNT(*) as total, COUNT(resolved_at) as resolved FROM market_data_quality_issues GROUP BY issue_code"):
    print(f"  {r[0]:<35} total={r[1]:>9}  resolved={r[2]:>9}")

# ۵. تحلیل 2260 instrument با <100 رکورد — کِی اضافه شدند؟
print("\n=== ۵. instrument های <100 — چه زمانی به DB اضافه شدند؟ ===")
q = """
    SELECT i.instrument_id, i.symbol, i.instrument_type, i.fetched_at,
           (SELECT COUNT(*) FROM market_history_records h WHERE h.instrument_id = i.instrument_id) as n
    FROM instruments i
    WHERE i.instrument_id IN (
        SELECT instrument_id FROM market_history_records
        GROUP BY instrument_id HAVING COUNT(*) < 100
    )
    ORDER BY n ASC
    LIMIT 20
"""
for r in cur.execute(q):
    print(f"  n={r[4]:>3}  {r[2]:<20}  {r[0]:<20}  {r[1]:<15}  fetched={r[3][:10] if r[3] else '?'}")

# ۶. آیا <100 ها instrument_type خاص هستند؟
print("\n=== ۶. توزیع instrument_type در bucket <100 ===")
q2 = """
    SELECT i.instrument_type, COUNT(*) as n
    FROM instruments i
    WHERE i.instrument_id IN (
        SELECT instrument_id FROM market_history_records
        GROUP BY instrument_id HAVING COUNT(*) < 100
    )
    GROUP BY i.instrument_type ORDER BY n DESC
"""
for r in cur.execute(q2):
    print(f"  {r[1]:>5}  {r[0]}")

# ۷. توزیع instrument_type در bucket 1000+
print("\n=== ۷. توزیع instrument_type در bucket 1000+ ===")
q3 = """
    SELECT i.instrument_type, COUNT(*) as n
    FROM instruments i
    WHERE i.instrument_id IN (
        SELECT instrument_id FROM market_history_records
        GROUP BY instrument_id HAVING COUNT(*) >= 1000
    )
    GROUP BY i.instrument_type ORDER BY n DESC
"""
for r in cur.execute(q3):
    print(f"  {r[1]:>5}  {r[0]}")

# ۸. آخرین تاریخ در bucket <100 — چقدر قدیمی؟
print("\n=== ۸. بازه تاریخ در bucket <100 ===")
q4 = """
    SELECT MIN(source_date_raw), MAX(source_date_raw), COUNT(DISTINCT instrument_id)
    FROM market_history_records
    WHERE instrument_id IN (
        SELECT instrument_id FROM market_history_records
        GROUP BY instrument_id HAVING COUNT(*) < 100
    )
"""
r = cur.execute(q4).fetchone()
print(f"  min={r[0]}  max={r[1]}  instruments={r[2]}")

con.close()
