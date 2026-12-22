#!/usr/bin/env python3
"""B11: aggregate intraday + realtime endpoint discovery + dashboard views"""
import sqlite3, sys, os, json, subprocess, urllib.request, gzip, time
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch11")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"

def P(s=""): print(s, flush=True)

def http_get(url, timeout=15):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except Exception:
        return None


def main():
    t0 = time.time()
    P(f"═══ B11 DASHBOARD — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b11_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b11_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # ─── 1. Aggregate intraday from 1MIN → 5/15/30/60
    P("\n【۱】 Aggregate intraday (from 1MIN snapshots)")
    cur.execute("DELETE FROM market_intraday_snapshots WHERE timeframe != '1MIN'")
    con.commit()

    # Load all 1MIN rows
    rows_1min = cur.execute("""
        SELECT instrument_id, symbol, trade_time, open_price, high_price, low_price, close_price, volume
        FROM market_intraday_snapshots WHERE timeframe='1MIN' ORDER BY instrument_id, trade_time
    """).fetchall()

    by_inst = defaultdict(list)
    for r in rows_1min:
        by_inst[r["instrument_id"]].append(dict(r))

    def agg_window(rows, minutes):
        # Group by 5/15/30/60 minute bucket
        buckets = defaultdict(list)
        for r in rows:
            try:
                hh, mm = r["trade_time"].split(":")
                total_min = int(hh)*60 + int(mm)
                bucket_min = (total_min // minutes) * minutes
                bk = f"{bucket_min//60:02d}:{bucket_min%60:02d}"
                buckets[bk].append(r)
            except: continue
        out = []
        for bk in sorted(buckets):
            grp = buckets[bk]
            opens = [g["open_price"] for g in grp if g["open_price"]]
            highs = [g["high_price"] for g in grp if g["high_price"]]
            lows = [g["low_price"] for g in grp if g["low_price"]]
            closes = [g["close_price"] for g in grp if g["close_price"]]
            vols = [g["volume"] for g in grp if g["volume"] is not None]
            if not closes: continue
            out.append({
                "time": bk,
                "open": opens[0] if opens else closes[0],
                "high": max(highs) if highs else closes[0],
                "low": min(lows) if lows else closes[0],
                "close": closes[-1],
                "volume": sum(vols) if vols else 0
            })
        return out

    INS_ITD = "INSERT OR IGNORE INTO market_intraday_snapshots (symbol,instrument_id,timeframe,trade_time,open_price,high_price,low_price,close_price,volume,source_id,fetched_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)"
    added = defaultdict(int)
    for iid, rows in by_inst.items():
        sym = rows[0]["symbol"]
        ts_now = datetime.now().isoformat()
        for tf, mins in [("5MIN", 5), ("15MIN", 15), ("30MIN", 30), ("HOURLY", 60)]:
            agg = agg_window(rows, mins)
            for row in agg:
                cur.execute(INS_ITD, (sym, iid, tf, row["time"],
                    row["open"], row["high"], row["low"], row["close"],
                    row["volume"], "intraday_agg", ts_now))
                if cur.rowcount > 0: added[tf] += 1
    con.commit()
    P(f"  added: {dict(added)}")
    P(f"  total intraday rows: {cur.execute('SELECT COUNT(*) FROM market_intraday_snapshots').fetchone()[0]}")

    # ─── 2. Realtime endpoint discovery
    P("\n【۲】 Realtime endpoint discovery")
    sample = cur.execute("SELECT instrument_id, symbol FROM instruments WHERE symbol='خودرو'").fetchone()
    iid = sample["instrument_id"]; sym = sample["symbol"]

    endpoints = [
        ("MarketWatchInit",  f"http://old.tsetmc.com/tsev2/data/MarketWatchInit.aspx?h=0&r=0"),
        ("instinfofast",     f"http://old.tsetmc.com/tsev2/data/instinfofast.aspx?i={iid}&c=57+"),
        ("InstInfo",         f"http://old.tsetmc.com/tsev2/data/InstInfo.aspx?i={iid}"),
        ("ClosingPrice",     f"http://old.tsetmc.com/tsev2/data/ClosingPrice.aspx?i={iid}"),
        ("ClientTypeAll",    f"http://old.tsetmc.com/tsev2/data/ClientTypeAll.aspx"),
    ]
    working_rt = None
    for name, url in endpoints:
        txt = http_get(url, 10)
        if not txt: P(f"  {name:<20} ✗ timeout"); continue
        n = len(txt)
        head = txt[:100].replace("\n", " ")
        P(f"  {name:<20} ✓ {n}c :: {head[:80]}")
        if not working_rt and n > 50: working_rt = (name, url, txt)

    # ─── 3. Parse MarketWatchInit (best realtime source)
    P("\n【۳】 Parse MarketWatchInit if available")
    rt_inserted = 0
    txt = http_get("http://old.tsetmc.com/tsev2/data/MarketWatchInit.aspx?h=0&r=0", 15)
    if txt and ";" in txt:
        # Format: header@...@...@;data1@data2@...;data1@data2@...;...
        # Row format: insCode@isin@symbol@name@...@last@close@...@volume@...@trades@...
        lines = txt.split(";")
        if len(lines) > 2:
            INS_RT = "INSERT OR IGNORE INTO market_realtime_snapshots (symbol,instrument_id,last_price,close_price,volume,trades,high,low,previous_close,source_id,fetched_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)"
            ts_now = datetime.now().isoformat()
            ok_rows = 0
            for line in lines[2:]:
                p = line.split("@")
                if len(p) < 10: continue
                try:
                    ins_code = p[0].strip()
                    symbol = p[2].strip() if len(p) > 2 else ""
                    # Common fields in MWInit: insCode, isin, symbol, name, ..., last, close, ...
                    # Try to identify last/close/volume positions
                    # Conservative: skip if can't parse cleanly
                    if not ins_code.isdigit(): continue
                    # fallback pattern: last at index 8, close at 9, vol at 10...
                    last_p = float(p[8]) if len(p) > 8 else 0
                    close_p = float(p[9]) if len(p) > 9 else 0
                    vol = float(p[10]) if len(p) > 10 else 0
                    if last_p == 0 and close_p == 0: continue
                    cur.execute(INS_RT, (symbol, ins_code, last_p, close_p, vol, 0, 0, 0, 0, "tsetmc_mwinit", ts_now))
                    if cur.rowcount > 0: ok_rows += 1
                except: continue
            con.commit()
            rt_inserted = ok_rows
    P(f"  realtime rows inserted: {rt_inserted}")

    # ─── 4. Create 6 dashboard SQL views
    P("\n【۴】 Create dashboard views")
    views = {
        "v_dashboard_overview": """
            SELECT snapshot_id, snapshot_date, total_stocks, advancers, decliners, unchanged,
                   avg_change_pct, market_breadth_pct, overbought_count, oversold_count,
                   macd_bullish_count, macd_bearish_count, uptrend_count, downtrend_count,
                   regime, calculated_at
            FROM market_overview_snapshots
            ORDER BY snapshot_id DESC LIMIT 1
        """,
        "v_dashboard_top_gainers": """
            SELECT rank, symbol, instrument_id, value as change_pct, close_price
            FROM market_rankings WHERE ranking_type='top_gainers'
            ORDER BY rank LIMIT 20
        """,
        "v_dashboard_top_losers": """
            SELECT rank, symbol, instrument_id, value as change_pct, close_price
            FROM market_rankings WHERE ranking_type='top_losers'
            ORDER BY rank LIMIT 20
        """,
        "v_dashboard_top_volume": """
            SELECT rank, symbol, instrument_id, value as value_irt, close_price
            FROM market_rankings WHERE ranking_type='top_value'
            ORDER BY rank LIMIT 20
        """,
        "v_dashboard_screeners": """
            SELECT screener_type, symbol, close_price, change_pct, rsi, trend, macd_state
            FROM stock_screeners WHERE screener_type IN ('oversold','overbought','breakout','bullish_trend')
            ORDER BY screener_type, rsi
        """,
        "v_dashboard_latest_signals": """
            SELECT r.symbol, r.calculation_key, r.result_json
            FROM indicator_calculation_runs r
            WHERE r.calculation_key IN ('TA_RSI_STATE_1d','TA_MACD_STATE_1d')
              AND r.instrument_id IN (SELECT instrument_id FROM market_rankings WHERE ranking_type='top_gainers' LIMIT 5)
        """,
    }
    for name, sql in views.items():
        cur.execute(f"DROP VIEW IF EXISTS {name}")
        cur.execute(f"CREATE VIEW {name} AS {sql}")
    con.commit()
    P(f"  created: {len(views)} views")

    # ─── 5. Export JSON for immediate consumption
    P("\n【۵】 Export JSON dashboards")
    json_dir = OUT / "dashboards"
    json_dir.mkdir(exist_ok=True)

    def dump(query, path):
        try:
            rows = cur.execute(query).fetchall()
            data = [dict(r) for r in rows]
            (json_dir / path).write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str))
            return len(data)
        except Exception as e:
            P(f"  {path} ERR: {e}")
            return 0

    n_ov = dump("SELECT * FROM v_dashboard_overview", "01_overview.json")
    n_tg = dump("SELECT * FROM v_dashboard_top_gainers", "02_top_gainers.json")
    n_tl = dump("SELECT * FROM v_dashboard_top_losers", "03_top_losers.json")
    n_tv = dump("SELECT * FROM v_dashboard_top_volume", "04_top_volume.json")
    n_sc = dump("SELECT * FROM v_dashboard_screeners", "05_screeners.json")
    P(f"  JSON files: {n_ov} overview, {n_tg} gainers, {n_tl} losers, {n_tv} volume, {n_sc} screeners")

    # ─── 6. Final status
    P("\n【۶】 Final")
    P(f"  market_intraday_snapshots: {cur.execute('SELECT COUNT(*) FROM market_intraday_snapshots').fetchone()[0]}")
    P(f"  market_realtime_snapshots: {cur.execute('SELECT COUNT(*) FROM market_realtime_snapshots').fetchone()[0]}")
    P(f"  views: {len(views)}")
    P(f"  JSON files: {len(list(json_dir.glob('*.json')))}")
    P(f"  elapsed: {time.time()-t0:.0f}s")

    con.close()
    P(f"\n✅ B11 COMPLETE")
    P(f"  dashboards dir: {json_dir}")
    P(f"  runtime: {time.time()-t0:.0f}s")

if __name__ == "__main__":
    main()
