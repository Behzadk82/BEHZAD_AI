#!/usr/bin/env python3
"""R1-FIX2: bonds→اوراق + find فملی"""
import sqlite3, gzip, urllib.request, time
from datetime import datetime, timezone
DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
def P(s=""): print(s, flush=True)

def get(url, timeout=15):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except: return None

def fetch_instinfofast(iid):
    txt = get(f"http://old.tsetmc.com/tsev2/data/instinfofast.aspx?i={iid}&c=57+")
    if not txt: return None
    parts = txt.split(";")[0].split(",")
    if len(parts) < 11: return None
    try:
        return {"last": float(parts[2] or 0), "close": float(parts[3] or 0),
                "yesterday": float(parts[5] or 0), "high": float(parts[6] or 0),
                "low": float(parts[7] or 0), "volume": float(parts[8] or 0),
                "value": float(parts[9] or 0), "mcap": float(parts[10] or 0)}
    except: return None

def main():
    P(f"═══ R1-FIX2 — {datetime.now().strftime('%Y%m%d_%H%M%S')} ═══")
    con = sqlite3.connect(DB, timeout=120)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # §1 FIND فملی
    P("\n【۱】 Search فملی")
    for pat in ['فملی', 'فملى']:
        r = cur.execute("SELECT instrument_id, symbol, name FROM instruments WHERE symbol=?", (pat,)).fetchone()
        P(f"  exact '{pat}': {'FOUND: ' + r['symbol'] if r else 'NOT FOUND'}")
    r = cur.execute("SELECT instrument_id, symbol, name FROM instruments WHERE name LIKE '%مس ایران%' OR name LIKE '%ملی صنایع مس%' LIMIT 5").fetchall()
    P(f"  by name '%مس ایران%': {len(r)}")
    for x in r: P(f"    {x['symbol']} | {x['name'][:60]}")

    # §2 Diagnose اراد
    P("\n【۲】 Diagnose اراد1634")
    r = cur.execute("SELECT instrument_id, symbol, name, instrument_type, instrument_type_title, isin FROM instruments WHERE symbol='اراد1634'").fetchone()
    if r:
        P(f"  name: {(r['name'] or '')[:60]}")
        P(f"  type: {r['instrument_type']}")
        P(f"  title: {r['instrument_type_title']}")
        P(f"  isin: {r['isin']}")

    # §3 FIX bonds by name keyword + symbol prefix
    P("\n【۳】 Fix bonds")
    cur.execute("""
        UPDATE instrument_identity_registry SET instrument_type='اوراق بدهی'
        WHERE instrument_type='سهام'
          AND instrument_id IN (
              SELECT instrument_id FROM instruments
              WHERE name LIKE '%مرابحه%' OR name LIKE '%صکوک%'
                 OR name LIKE '%سلف%' OR name LIKE '%مشارکت مدنی%'
                 OR name LIKE '%اوراق بدهی%' OR symbol LIKE 'اراد%'
          )
    """)
    P(f"  bonds reclassified: {cur.rowcount}")
    con.commit()

    # §4 Clean valuation
    P("\n【۴】 Clean valuation_v2")
    cur.execute("""
        DELETE FROM valuation_snapshots_v2
        WHERE instrument_id IN (
            SELECT instrument_id FROM instrument_identity_registry WHERE instrument_type='اوراق بدهی'
        )
    """)
    P(f"  removed: {cur.rowcount}")
    P(f"  remaining: {cur.execute('SELECT COUNT(*) FROM valuation_snapshots_v2').fetchone()[0]}")
    con.commit()

    # §5 Top 15 after fix
    P("\n【۵】 Top 15 by market cap")
    for r in cur.execute("SELECT symbol, market_cap, close_price, market_cap_tier FROM valuation_snapshots_v2 ORDER BY market_cap DESC LIMIT 15"):
        P(f"  {r['symbol']:<15} {r['market_cap']/1e12:>8.2f} T  close={r['close_price']:.0f}  [{r['market_cap_tier']}]")

    # §6 Add فملی if found
    P("\n【۶】 Add فملی")
    fملی = cur.execute("SELECT instrument_id, symbol FROM instruments WHERE name LIKE '%ملی صنایع مس%' OR name LIKE '%مس ایران%' LIMIT 1").fetchone()
    if not fملی:
        P("  ✗ فملی NOT in instruments — skipped")
    else:
        iid = fملی['instrument_id']; sym = fملی['symbol']
        P(f"  found: {sym} (iid={iid})")
        if cur.execute("SELECT 1 FROM valuation_snapshots_v2 WHERE instrument_id=?", (iid,)).fetchone():
            P("  already in valuation")
        else:
            info = fetch_instinfofast(iid)
            if not info:
                P("  instinfofast failed")
            else:
                hist = cur.execute("SELECT close_price, high_price, low_price, volume FROM market_history_records WHERE instrument_id=? AND volume>0 ORDER BY source_date_raw DESC LIMIT 260", (iid,)).fetchall()
                if len(hist) < 20:
                    P(f"  <20 days history ({len(hist)})")
                else:
                    closes = [h[0] for h in hist]; highs = [h[1] for h in hist]
                    lows = [h[2] for h in hist]; vols = [h[3] for h in hist]
                    c = info["close"] or info["last"]
                    r1 = (c-closes[1])/closes[1]*100 if len(closes)>1 and closes[1] else 0
                    r5 = (c-closes[5])/closes[5]*100 if len(closes)>5 and closes[5] else 0
                    r20 = (c-closes[20])/closes[20]*100 if len(closes)>20 and closes[20] else 0
                    r60 = (c-closes[60])/closes[60]*100 if len(closes)>60 and closes[60] else 0
                    w = min(252, len(closes))
                    h52 = max(highs[:w]); l52 = min(lows[:w])
                    pos = (c-l52)/(h52-l52)*100 if (h52-l52)>0 else 50
                    v20 = sum(vols[:20])/20 if vols else 0
                    t20 = sum(v*p for v,p in zip(vols[:20], closes[:20]))/20 if vols and closes else 0
                    mcap = info["mcap"]
                    tier = "large" if mcap>=200e12 else "mid_large" if mcap>=50e12 else "mid" if mcap>=10e12 else "small" if mcap>=1e12 else "micro"
                    ts_now = datetime.now(timezone.utc).isoformat()
                    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                    cur.execute("""INSERT INTO valuation_snapshots_v2
                        (snapshot_date, symbol, instrument_id, last_price, close_price, yesterday,
                         high, low, volume, value, market_cap, market_cap_tier,
                         ret_1d, ret_5d, ret_20d, ret_60d, high_52w, low_52w, position_52w_pct,
                         volume_avg_20, turnover_avg_20, calculated_at)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (today, sym, iid, info["last"], c, info["yesterday"],
                         info["high"], info["low"], info["volume"], info["value"],
                         mcap, tier, round(r1,3), round(r5,3), round(r20,3), round(r60,3),
                         round(h52,2), round(l52,2), round(pos,2), round(v20,0), round(t20,0), ts_now))
                    con.commit()
                    P(f"  ✓ added: mcap={mcap/1e12:.2f}T tier={tier}")

    # §7 Final distribution
    P("\n【۷】 Distribution")
    for r in cur.execute("SELECT instrument_type, COUNT(*) FROM instrument_identity_registry GROUP BY instrument_type ORDER BY 2 DESC LIMIT 15"):
        P(f"    {r[1]:>5}  {r[0]}")

    con.close()
    P(f"\n✅ R1-FIX2 DONE")

if __name__ == "__main__":
    main()
