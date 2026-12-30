#!/usr/bin/env python3
"""Stage 06 Macro — try fetching inflation/rates/gold from CBI & TC"""
import sqlite3, gzip, urllib.request, re, sys
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"

def P(s=""): print(s, flush=True)

def get(url, headers=None, timeout=20):
    try:
        h = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate"}
        if headers: h.update(headers)
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except: return None

def main():
    P("="*60)
    P("STAGE 06 — MACRO EXPANSION")
    P("="*60)

    con = sqlite3.connect(DB, timeout=60)
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    ts = datetime.now().isoformat()
    today = datetime.now().strftime("%Y-%m-%d")

    # Try CBI main page for gold / coins
    P("\n[1] CBI main page for gold")
    resp = get("https://www.cbi.ir/", {"Referer": "https://www.cbi.ir/"})
    if resp:
        P(f"  got {len(resp)} bytes")
        persian = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        # Gold / coin patterns
        gold_patterns = [
            r"(?:طلا|سکه)[^\d]{0,60}([\d۰-۹,\.]+)",
            r"GOLD[^\d]{0,40}([\d۰-۹,\.]+)",
        ]
        gold_val = None
        for pat in gold_patterns:
            m = re.search(pat, resp, re.DOTALL | re.IGNORECASE)
            if m:
                raw = m.group(1).translate(persian).replace(",", "")
                try:
                    v = float(raw)
                    if v > 1000000: gold_val = v; break
                except: pass
        if gold_val:
            P(f"  GOLD_IRR = {gold_val:,.0f}")
            # Store series
            cur.execute("SELECT series_id FROM macro_series WHERE indicator_code='GOLD_IRR'").fetchone()
            existing = cur.execute("SELECT series_id FROM macro_series WHERE indicator_code='GOLD_IRR'").fetchone()
            if not existing:
                cur.execute("""INSERT INTO macro_series
                    (series_id, indicator_code, display_name, category, country_code,
                     frequency, unit, currency_code, seasonal_adjustment, source_id,
                     source_name, source_url, source_status, source_timezone,
                     created_at, updated_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    ("MACRO-GOLD_IRR", "GOLD_IRR", "Gold price (IRR)", "commodities_bonds",
                     "IR", "daily", "IRR", "XAU", "NONE", "cbi.ir",
                     "Central Bank of Iran", "https://www.cbi.ir/", "connected", "Asia/Tehran",
                     ts, ts))
            # Store observation
            cur.execute("""INSERT OR IGNORE INTO macro_observations
                (series_id, period_start, period_end, value, frequency, unit,
                 currency_code, source_reference, source_published_at, retrieved_at,
                 source_timezone, revision_label, raw_payload_json, data_hash, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                ("MACRO-GOLD_IRR", today, today, gold_val, "daily", "IRR", "XAU",
                 "https://www.cbi.ir/", ts, ts, "Asia/Tehran", "initial",
                 f'{{"gold": {gold_val}}}',
                 f"GOLD_IRR|{today}|{gold_val}", ts))
            con.commit()
            P("  ✓ stored GOLD_IRR")
    else:
        P("  CBI unavailable")

    # Try TGJU for gold (alternative)
    P("\n[2] TGJU alternative")
    resp = get("https://www.tgju.org/")
    if resp:
        P(f"  got {len(resp)} bytes")
        # Just check if accessible (for future)
        P("  ✓ TGJU accessible (for future expansion)")

    # Report
    P("\n" + "="*60)
    P("FINAL SUMMARY")
    P("="*60)
    P("\n  macro_series:")
    for r in cur.execute("SELECT indicator_code, display_name, source_id FROM macro_series"):
        P(f"    {r['indicator_code']:<15} {r['display_name']:<30} [{r['source_id']}]")

    P("\n  macro_observations:")
    for r in cur.execute("SELECT series_id, period_start, value, unit FROM macro_observations ORDER BY rowid DESC LIMIT 10"):
        P(f"    {r['series_id']:<22} {r['period_start']} = {r['value']:,.0f} {r['unit']}")

    con.close()
    P("\n✅ STAGE 06 MACRO EXPANSION COMPLETE")

if __name__ == "__main__":
    try: main()
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
