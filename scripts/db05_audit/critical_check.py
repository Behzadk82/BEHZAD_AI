#!/usr/bin/env python3
"""تشخیص بحرانی: آیا volume>0 یا trade_count>0 در history هست؟"""
import sqlite3, json

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=60)
con.row_factory = sqlite3.Row
cur = con.cursor()

print("=== ۱. حجم رکوردهای history با volume>0 / trade_count>0 / value>0 ===")
for col in ["volume", "value", "trade_count"]:
    n_pos = cur.execute(f'SELECT COUNT(*) FROM market_history_records WHERE "{col}" > 0').fetchone()[0]
    n_neg = cur.execute(f'SELECT COUNT(*) FROM market_history_records WHERE "{col}" < 0').fetchone()[0]
    n_zero = cur.execute(f'SELECT COUNT(*) FROM market_history_records WHERE "{col}" = 0').fetchone()[0]
    n_null = cur.execute(f'SELECT COUNT(*) FROM market_history_records WHERE "{col}" IS NULL').fetchone()[0]
    print(f"  {col:<15} >0: {n_pos:>9}  =0: {n_zero:>9}  <0: {n_neg}  NULL: {n_null}")

print("\n=== ۲. توزیع close_price / open_price ===")
for col in ["open_price", "close_price", "previous_close", "high_price", "low_price"]:
    r = cur.execute(f'SELECT MIN("{col}"), MAX("{col}"), AVG("{col}") FROM market_history_records WHERE "{col}" IS NOT NULL').fetchone()
    print(f"  {col:<15} min={r[0]} max={r[1]} avg={r[2]}")

print("\n=== ۳. رکوردهای با close_price > 1 (اگر وجود دارد) ===")
n = cur.execute("SELECT COUNT(*) FROM market_history_records WHERE close_price > 1").fetchone()[0]
print(f"  close_price > 1: {n}")

print("\n=== ۴. رکوردهای با volume > 0 — نمونه ===")
rows = cur.execute("SELECT * FROM market_history_records WHERE volume > 0 LIMIT 5").fetchall()
if rows:
    for r in rows:
        print(f"  {r['history_id']} {r['instrument_id']} {r['symbol']} date={r['source_date_raw']} O={r['open_price']} C={r['close_price']} V={r['volume']} T={r['trade_count']}")
else:
    print("  هیچ رکوردی با volume>0 وجود ندارد!")

print("\n=== ۵. تعداد distinct source_date_raw ===")
r = cur.execute("SELECT COUNT(DISTINCT source_date_raw) FROM market_history_records").fetchone()[0]
print(f"  distinct dates: {r}")

print("\n=== ۶. نمونه ۱۰ date اخیر + تعداد رکورد ===")
for r in cur.execute("SELECT source_date_raw, COUNT(*) FROM market_history_records GROUP BY source_date_raw ORDER BY source_date_raw DESC LIMIT 10"):
    print(f"  {r[0]}  {r[1]} records")

print("\n=== ۷. آیا تاریخ‌ها با تقویم معاملاتی ایران همخوانی دارند؟ ===")
print("  (باید روزهای کاری ایران باشند، نه تعطیلات رسمی)")
for r in cur.execute("SELECT source_date_raw, COUNT(*) as n FROM market_history_records GROUP BY source_date_raw ORDER BY n DESC LIMIT 15"):
    print(f"  {r[0]}  {r[1]} records")

print("\n=== ۸. نمونه instrument پر (بیشترین رکورد) با تاریخچه ===")
top = cur.execute("SELECT instrument_id, symbol, COUNT(*) as n FROM market_history_records GROUP BY instrument_id ORDER BY n DESC LIMIT 3").fetchall()
for t in top:
    print(f"\n  {t['symbol']} ({t['instrument_id']}) — {t['n']} رکورد")
    for h in cur.execute(f"SELECT history_id, source_date_raw, open_price, close_price, volume, trade_count FROM market_history_records WHERE instrument_id=? ORDER BY source_date_raw DESC LIMIT 8", (t['instrument_id'],)):
        print(f"    {h['source_date_raw']}  O={h['open_price']:<10} C={h['close_price']:<10} V={h['volume']:<15} T={h['trade_count']}")

print("\n=== ۹. رکوردهای سهام (نه مشتقه/ETF) — نمونه ===")
q = """
    SELECT h.history_id, h.symbol, h.source_date_raw, h.open_price, h.close_price, h.volume, h.trade_count
    FROM market_history_records h
    INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
    WHERE r.instrument_type = 'سهام'
    ORDER BY h.history_id LIMIT 10
"""
for r in cur.execute(q):
    print(f"  {r['symbol']:<15} {r['source_date_raw']}  O={r['open_price']:<10} C={r['close_price']:<10} V={r['volume']:<12} T={r['trade_count']}")

print("\n=== ۱۰. رکوردهای سهام با volume>0 ===")
q = """
    SELECT COUNT(*) FROM market_history_records h
    INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
    WHERE r.instrument_type = 'سهام' AND h.volume > 0
"""
n = cur.execute(q).fetchone()[0]
print(f"  سهام با volume>0: {n}")

print("\n=== ۱۱. instrument های <100 (fix خطای قبلی) ===")
q = """
    SELECT i.instrument_id, COALESCE(i.symbol,'?'), COALESCE(i.instrument_type,'?'),
           COUNT(*) as n
    FROM market_history_records h
    INNER JOIN instruments i ON h.instrument_id = i.instrument_id
    GROUP BY h.instrument_id HAVING COUNT(*) < 100
    ORDER BY n ASC LIMIT 20
"""
for r in cur.execute(q):
    print(f"  n={r[3]:>3}  {r[2]:<25}  {r[0]:<22}  {r[1]}")

print("\n=== ۱۲. توزیع instrument_type در bucket <100 ===")
q = """
    SELECT COALESCE(i.instrument_type,'?'), COUNT(DISTINCT i.instrument_id)
    FROM instruments i
    WHERE i.instrument_id IN (
        SELECT instrument_id FROM market_history_records
        GROUP BY instrument_id HAVING COUNT(*) < 100
    )
    GROUP BY i.instrument_type ORDER BY 2 DESC
"""
for r in cur.execute(q):
    print(f"  {r[1]:>5}  {r[0]}")

print("\n=== ۱۳. توزیع instrument_type در bucket 1000+ ===")
q = """
    SELECT COALESCE(i.instrument_type,'?'), COUNT(DISTINCT i.instrument_id)
    FROM instruments i
    WHERE i.instrument_id IN (
        SELECT instrument_id FROM market_history_records
        GROUP BY instrument_id HAVING COUNT(*) >= 1000
    )
    GROUP BY i.instrument_type ORDER BY 2 DESC
"""
for r in cur.execute(q):
    print(f"  {r[1]:>5}  {r[0]}")

con.close()
