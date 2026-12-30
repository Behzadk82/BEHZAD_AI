#!/usr/bin/env python3
"""R1-FIX: fix classification + verify valuation"""
import sqlite3, gzip, urllib.request, time
from datetime import datetime, timezone

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"

def P(s=""): print(s, flush=True)

def get(url, timeout=15):
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except: return None

def fetch_instinfofast(iid):
    url = f"http://old.tsetmc.com/tsev2/data/instinfofast.aspx?i={iid}&c=57+"
    txt = get(url, 10)
    if not txt: return None
    parts = txt.split(";")[0].split(",")
    if len(parts) < 11: return None
    try:
        return {
            "last": float(parts[2] or 0),
            "close": float(parts[3] or 0),
            "yesterday": float(parts[5] or 0),
            "high": float(parts[6] or 0),
            "low": float(parts[7] or 0),
            "volume": float(parts[8] or 0),
            "value": float(parts[9] or 0),
            "mcap": float(parts[10] or 0),
        }
    except: return None

def main():
    P(f"═══ R1-FIX — {datetime.now().strftime('%Y%m%d_%H%M%S')} ═══")
    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # ═══ §1 DIAGNOSE ═══
    P("\n【۱】 Diagnose key stocks")
    for sym in ['فملی', 'فملی2', 'فارس', 'خودرو', 'اراد1634', 'شپنا', 'فولاد', 'وبملت']:
        row = cur.execute("""
            SELECT i.instrument_id, i.symbol, i.instrument_type_title, i.flow_title,
                   r.instrument_type
            FROM instruments i
            LEFT JOIN instrument_identity_registry r ON i.instrument_id = r.instrument_id
            WHERE i.symbol = ?
        """, (sym,)).fetchone()
        if not row:
            P(f"  {sym}: NOT FOUND"); continue
        v = cur.execute("SELECT market_cap, close_price FROM valuation_snapshots_v2 WHERE symbol=?", (sym,)).fetchone()
        v_str = f"mcap={v['market_cap']/1e12:.2f}T close={v['close_price']:.0f}" if v else "❌ NOT in valuation"
        P(f"  {sym:<10} type={str(row['instrument_type'])[:20]:<22} cgr={str(row['instrument_type_title'])[:30]:<32} {v_str}")

    # ═══ §2 Verify instinfofast for فملی ═══
    P("\n【۲】 instinfofast for فملی")
    row = cur.execute("SELECT instrument_id FROM instruments WHERE symbol='فملی'").fetchone()
    if row:
        info = fetch_instinfofast(row['instrument_id'])
        if info:
            P(f"  last={info['last']} close={info['close']}")
            P(f"  mcap={info['mcap']:,.0f} ({info['mcap']/1e12:.2f} T)")
            P(f"  ← expected: shares ~17.5B × close = ~490 T ✅ if mcap≈490T")

    # ═══ §3 FIX classification ═══
    P("\n【۳】 Fix classification (bonds → اوراق بدهی)")
    # Bonds by instrument_type_title
    cur.execute("""
        UPDATE instrument_identity_registry
        SET instrument_type = 'اوراق بدهی'
        WHERE instrument_type LIKE 'سهام%'
          AND instrument_id IN (
              SELECT instrument_id FROM instruments
              WHERE instrument_type_title LIKE '%اوراق بدهی%'
                 OR instrument_type_title LIKE '%مرابحه%'
                 OR instrument_type_title LIKE '%مشارکت%'
                 OR instrument_type_title LIKE '%صکوک%'
          )
    """)
    bonds_fixed = cur.rowcount
    P(f"  bonds: {bonds_fixed}")

    # Other types
    for pats, new_type in [
        (['%ابزارهاي نوين مالي%', '%ابزارهای نوین مالی%'], 'ابزار نوین مالی'),
        (['%مشتقه%'], 'مشتقه'),
        (['%صندوق هاي قابل معامله%', '%صندوق های قابل معامله%'], 'ETF'),
        (['%صندوق هاي کالايي%', '%صندوق های کالایی%'], 'صندوق کالایی'),
        (['%عادي آتي%', '%عادی آتی%'], 'آتی'),
        (['%بورس کالا%'], 'بورس کالا'),
    ]:
        for pat in pats:
            cur.execute("""
                UPDATE instrument_identity_registry
                SET instrument_type = ?
                WHERE instrument_type LIKE 'سهام%'
                  AND instrument_id IN (SELECT instrument_id FROM instruments WHERE instrument_type_title LIKE ?)
            """, (new_type, pat))
            if cur.rowcount > 0:
                P(f"  {new_type}: {cur.rowcount}")
    con.commit()

    P("\n  distribution after fix:")
    for r in cur.execute("SELECT instrument_type, COUNT(*) FROM instrument_identity_registry WHERE instrument_type IS NOT NULL GROUP BY instrument_type ORDER BY 2 DESC LIMIT 20"):
        P(f"    {r[1]:>5}  {r[0]}")

    # ═══ §4 Clean valuation_v2 ═══
    P("\n【۴】 Clean valuation_v2 (remove non-stocks)")
    cur.execute("""
        DELETE FROM valuation_snapshots_v2
        WHERE instrument_id IN (
            SELECT r.instrument_id FROM instrument_identity_registry r
            WHERE r.instrument_type NOT LIKE 'سهام%'
        )
    """)
    P(f"  deleted: {cur.rowcount}")
    P(f"  remaining: {cur.execute('SELECT COUNT(*) FROM valuation_snapshots_v2').fetchone()[0]}")
    con.commit()

    # ═══ §5 Re-fetch missing important stocks ═══
    P("\n【۵】 Re-fetch missing important stocks")
    important = ['فملی', 'فارس', 'فولاد', 'شپنا', 'خودرو', 'وبملت', 'شتران']
    missing = []
    for sym in important:
        if cur.execute("SELECT 1 FROM valuation_snapshots_v2 WHERE symbol=?", (sym,)).fetchone():
            continue
        row = cur.execute("SELECT instrument_id FROM instruments WHERE symbol=?", (sym,)).fetchone()
        if row: missing.append((sym, row['instrument_id']))

    P(f"  missing: {len(missing)}")
    if missing:
        ts_now = datetime.now(timezone.utc).isoformat()
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        for sym, iid in missing:
            info = fetch_instinfofast(iid)
            if not info: 
                P(f"    {sym}: ✗"); continue
            hist = cur.execute("""
                SELECT close_price, high_price, low_price, volume
                FROM market_history_records WHERE instrument_id=? AND volume>0
                ORDER BY source_date_raw DESC LIMIT 260
            """, (iid,)).fetchall()
            if len(hist) < 20:
                P(f"    {sym}: <20 days history"); continue
            closes = [h[0] for h in hist]; highs = [h[1] for h in hist]
            lows = [h[2] for h in hist]; vols = [h[3] for h in hist]
            c = info["close"] or info["last"]
            if c <= 10: continue
            r1 = (c-closes[1])/closes[1]*100 if len(closes)>1 and closes[1] else 0
            r5 = (c-closes[5])/closes[5]*100 if len(closes)>5 and closes[5] else 0
            r20 = (c-closes[20])/closes[20]*100 if len(closes)>20 and closes[20] else 0
            r60 = (c-closes[60])/closes[60]*100 if len(closes)>60 and closes[60] else 0
            w = min(252, len(closes))
            h52 = max(highs[:w]); l52 = min(lows[:w])
            pos = (c-l52)/(h52-l52)*100 if (h52-l52)>0 else 50
            v20 = float(sum(vols[:20])/20) if vols else 0
            t20 = float(sum(v*p for v,p in zip(vols[:20], closes[:20]))/20) if vols and closes else 0
            mcap = info["mcap"]
            tier = "large" if mcap>=200e12 else "mid_large" if mcap>=50e12 else "mid" if mcap>=10e12 else "small" if mcap>=1e12 else "micro"
            try:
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
                P(f"    {sym}: ✓ mcap={mcap/1e12:.1f}T [{tier}]")
            except Exception as e:
                P(f"    {sym}: insert err {e}")
            time.sleep(0.3)

    # ═══ §6 VERIFY ═══
    P("\n【۶】 VERIFY — top 10 by market_cap")
    for r in cur.execute("SELECT symbol, market_cap, close_price, market_cap_tier FROM valuation_snapshots_v2 ORDER BY market_cap DESC LIMIT 10"):
        P(f"  {r['symbol']:<15} {r['market_cap']/1e12:>8.2f} T  close={r['close_price']:.0f}  [{r['market_cap_tier']}]")

    P("\n  توزیع tier:")
    for r in cur.execute("SELECT market_cap_tier, COUNT(*) FROM valuation_snapshots_v2 GROUP BY market_cap_tier ORDER BY 2 DESC"):
        P(f"    {r[0] or 'null':<12} {r[1]:>5}")

    # ═══ FINAL ═══
    P("\n" + "="*55)
    P("R1-FIX SUMMARY")
    P("="*55)
    P(f"  bonds fixed:         {bonds_fixed}")
    P(f"  valuation_v2 total:  {cur.execute('SELECT COUNT(*) FROM valuation_snapshots_v2').fetchone()[0]}")
    n_real = cur.execute("SELECT COUNT(*) FROM instrument_identity_registry WHERE instrument_type LIKE 'سهام%'").fetchone()[0]
    P(f"  real stocks:         {n_real}")
    P(f"  PDF:                 BLOCKED (Codal requires JS)")

    con.close()
    P(f"\n✅ R1-FIX DONE")

if __name__ == "__main__":
    main()
