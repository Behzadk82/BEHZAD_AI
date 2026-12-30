#!/usr/bin/env python3
"""B7-MULTI-TIMEFRAME: full data layer — 6 aggregations + intraday test"""
import sqlite3, sys, os, json, subprocess, urllib.request, gzip, time
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch7")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)


class HistoricalStockDataRequest:
    """Multi-timeframe historical data fetcher"""
    
    SUPPORTED_TIMEFRAMES = [
        "DAILY", "WEEKLY", "MONTHLY", "QUARTERLY", "SEMIANNUAL", "YEARLY",
        "HOURLY", "30MIN", "15MIN", "5MIN", "1MIN", "REALTIME"
    ]
    
    def __init__(self, symbol, start_date, end_date, db_connection):
        self.symbol = symbol
        self.start_date = start_date
        self.end_date = end_date
        self.con = db_connection
    
    def request(self, timeframe):
        if timeframe not in self.SUPPORTED_TIMEFRAMES:
            raise ValueError(f"Unsupported timeframe: {timeframe}")
        
        if timeframe == "DAILY":
            return self._fetch_daily()
        elif timeframe in ["WEEKLY", "MONTHLY", "QUARTERLY", "SEMIANNUAL", "YEARLY"]:
            return self._fetch_aggregate(timeframe)
        else:
            return self._fetch_intraday(timeframe)
    
    def _resolve_id(self):
        r = self.con.execute("SELECT instrument_id FROM instruments WHERE instrument_id=?", (self.symbol,)).fetchone()
        if r: return r[0]
        r = self.con.execute("SELECT instrument_id FROM instruments WHERE symbol=?", (self.symbol,)).fetchone()
        if r: return r[0]
        raise ValueError(f"Not found: {self.symbol}")
    
    def _fetch_daily(self):
        iid = self._resolve_id()
        rows = self.con.execute("""
            SELECT source_date_raw, open_price, high_price, low_price, close_price,
                   previous_close, volume, value, trade_count, last_price
            FROM market_history_records
            WHERE instrument_id=? AND volume>0
              AND source_date_raw BETWEEN ? AND ?
            ORDER BY source_date_raw
        """, (iid, self.start_date, self.end_date)).fetchall()
        return [{
            "date": r[0], "open": r[1], "high": r[2], "low": r[3], "close": r[4],
            "previous_close": r[5], "volume": r[6], "value": r[7], "trades": r[8], "last_price": r[9]
        } for r in rows]
    
    def _fetch_aggregate(self, timeframe):
        iid = self._resolve_id()
        rows = self.con.execute("""
            SELECT period_start, period_end, open_price, high_price, low_price, close_price,
                   previous_close, volume, value, trade_count, last_price, days
            FROM market_data_timeframe_records
            WHERE instrument_id=? AND timeframe=?
              AND period_start >= ? AND period_end <= ?
            ORDER BY period_start
        """, (iid, timeframe, self.start_date, self.end_date)).fetchall()
        return [{
            "period_start": r[0], "period_end": r[1],
            "open": r[2], "high": r[3], "low": r[4], "close": r[5],
            "previous_close": r[6], "volume": r[7], "value": r[8],
            "trades": r[9], "last_price": r[10], "days": r[11]
        } for r in rows]
    
    def _fetch_intraday(self, timeframe):
        # See test results — intraday endpoint availability reported separately
        return []


def aggregate_daily(daily, timeframe):
    """Group daily records into timeframe"""
    if not daily: return []
    groups = defaultdict(list)
    
    for r in daily:
        d = str(r["date"])
        y = d[:4]; m = d[4:6]; day = d[6:8]
        if timeframe == "MONTHLY":
            key = f"{y}{m}"
        elif timeframe == "QUARTERLY":
            q = (int(m) - 1) // 3 + 1
            key = f"{y}Q{q}"
        elif timeframe == "SEMIANNUAL":
            h = 1 if int(m) <= 6 else 2
            key = f"{y}H{h}"
        elif timeframe == "YEARLY":
            key = y
        elif timeframe == "WEEKLY":
            # ISO week via datetime; fallback: 5-day blocks per year
            try:
                dt = datetime.strptime(d, "%Y%m%d")
                iso = dt.isocalendar()
                key = f"{iso[0]}W{iso[1]:02d}"
            except ValueError:
                key = f"{y}M{m}W{(int(day)-1)//5+1:02d}"
        groups[key].append(r)
    
    result = []
    for key in sorted(groups.keys()):
        rows = groups[key]
        opens = [x["open"] for x in rows if x["open"] is not None]
        highs = [x["high"] for x in rows if x["high"] is not None]
        lows = [x["low"] for x in rows if x["low"] is not None]
        closes = [x["close"] for x in rows if x["close"] is not None]
        vols = [x["volume"] for x in rows if x["volume"] is not None]
        vals = [x["value"] for x in rows if x["value"] is not None]
        trs = [x["trades"] for x in rows if x["trades"] is not None]
        result.append({
            "period_key": key,
            "period_start": str(rows[0]["date"]),
            "period_end": str(rows[-1]["date"]),
            "open": opens[0] if opens else None,
            "high": max(highs) if highs else None,
            "low": min(lows) if lows else None,
            "close": closes[-1] if closes else None,
            "previous_close": rows[0].get("previous_close"),
            "volume": sum(vols) if vols else 0,
            "value": sum(vals) if vals else 0,
            "trades": sum(trs) if trs else 0,
            "last_price": rows[-1].get("last_price"),
            "days": len(rows),
        })
    return result


def main():
    t_start = time.time()
    P(f"═══ B7-MULTI-TIMEFRAME — {TS} ═══")
    
    # Process check
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b7_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b7_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P(f"  process ✓")
    
    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=OFF")
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("PRAGMA cache_size=-100000")
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    
    # 1. Create table
    P("\n【۱】 Create market_data_timeframe_records")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS market_data_timeframe_records (
        record_id INTEGER PRIMARY KEY AUTOINCREMENT,
        instrument_id TEXT NOT NULL,
        symbol TEXT,
        timeframe TEXT NOT NULL,
        period_key TEXT NOT NULL,
        period_start TEXT NOT NULL,
        period_end TEXT NOT NULL,
        open_price REAL, high_price REAL, low_price REAL, close_price REAL,
        previous_close REAL,
        volume REAL, value REAL, trade_count REAL,
        last_price REAL, days INTEGER,
        price_unit TEXT DEFAULT 'IRR',
        volume_unit TEXT DEFAULT 'share',
        currency TEXT DEFAULT 'IRR',
        source_id TEXT, quality_status TEXT, calculated_at TEXT,
        UNIQUE(instrument_id, timeframe, period_key)
    )""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_mdtr_inst_tf ON market_data_timeframe_records(instrument_id, timeframe, period_start)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_mdtr_tf ON market_data_timeframe_records(timeframe)")
    con.commit()
    P("  ✓")
    
    # 2. Test intraday
    P("\n【۲】 Test TSETMC intraday endpoints")
    ins_row = cur.execute("SELECT instrument_id FROM instruments WHERE symbol='خودرو'").fetchone()
    if ins_row:
        ins = ins_row[0]
        for name, url in [
            ("old.IntraDayPrice t=1",  f"http://old.tsetmc.com/tsev2/chart/data/IntraDayPrice.aspx?i={ins}&t=1"),
            ("old.IntraDayPrice t=5",  f"http://old.tsetmc.com/tsev2/chart/data/IntraDayPrice.aspx?i={ins}&t=5"),
            ("old.IntraDayPrice t=60", f"http://old.tsetmc.com/tsev2/chart/data/IntraDayPrice.aspx?i={ins}&t=60"),
            ("cdn.GetIntraDayPrice",   f"http://cdn.tsetmc.com/api/IntraDayPrice/{ins}/0"),
        ]:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    data = r.read()
                    if data[:2] == b'\x1f\x8b': data = gzip.decompress(data)
                    txt = data.decode("utf-8", errors="replace")
                    ok = len(txt) > 50 and not txt.startswith("<!")
                    P(f"  {name:<30} {'✓' if ok else '✗'} {len(txt)}c :: {txt[:70]}")
            except Exception as e:
                P(f"  {name:<30} ✗ {str(e)[:60]}")
    
    # 3. Stocks
    P("\n【۳】 Stocks")
    stocks = cur.execute("""
        SELECT h.instrument_id, MAX(i.symbol) as symbol
        FROM market_history_records h
        INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
        LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
        WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
          AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
          AND h.volume > 0
        GROUP BY h.instrument_id HAVING COUNT(*) >= 30
    """).fetchall()
    stock_ids = [s["instrument_id"] for s in stocks]
    sym_map = {s["instrument_id"]: (s["symbol"] or "") for s in stocks}
    P(f"  stocks: {len(stock_ids)}")
    
    # 4. Clear old + Aggregate
    P("\n【۴】 Aggregate 5 timeframes from daily")
    n_old = cur.execute("SELECT COUNT(*) FROM market_data_timeframe_records").fetchone()[0]
    if n_old:
        P(f"  clearing old: {n_old}")
        cur.execute("DELETE FROM market_data_timeframe_records")
        con.commit()
    
    INSERT = "INSERT OR IGNORE INTO market_data_timeframe_records (instrument_id,symbol,timeframe,period_key,period_start,period_end,open_price,high_price,low_price,close_price,previous_close,volume,value,trade_count,last_price,days,source_id,quality_status,calculated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
    timeframes = ["WEEKLY", "MONTHLY", "QUARTERLY", "SEMIANNUAL", "YEARLY"]
    counts = {tf: 0 for tf in timeframes}
    batch = []
    BS = 2000
    processed = 0
    
    for iid in stock_ids:
        sym = sym_map.get(iid, "")
        rows = cur.execute("""
            SELECT source_date_raw, open_price, high_price, low_price, close_price,
                   previous_close, volume, value, trade_count, last_price
            FROM market_history_records
            WHERE instrument_id=? AND volume>0
            ORDER BY source_date_raw
        """, (iid,)).fetchall()
        if len(rows) < 30: continue
        
        daily = [{
            "date": r[0], "open": r[1], "high": r[2], "low": r[3], "close": r[4],
            "previous_close": r[5], "volume": r[6], "value": r[7], "trades": r[8], "last_price": r[9]
        } for r in rows]
        
        for tf in timeframes:
            agg = aggregate_daily(daily, tf)
            for rec in agg:
                batch.append((
                    iid, sym, tf, rec["period_key"], rec["period_start"], rec["period_end"],
                    rec["open"], rec["high"], rec["low"], rec["close"], rec["previous_close"],
                    rec["volume"], rec["value"], rec["trades"], rec["last_price"], rec["days"],
                    "daily_aggregation", "complete", datetime.now().isoformat()
                ))
                counts[tf] += 1
            
            if len(batch) >= BS:
                cur.executemany(INSERT, batch)
                con.commit()
                batch = []
        
        processed += 1
        if processed % 200 == 0:
            P(f"  {processed}/{len(stock_ids)}: {counts} ({time.time()-t_start:.0f}s)")
    
    if batch:
        cur.executemany(INSERT, batch)
        con.commit()
    
    P(f"\n  by timeframe:")
    for tf, n in counts.items():
        P(f"    {tf:<12} {n:>8}")
    
    # 5. Demo class
    P("\n【۵】 HistoricalStockDataRequest demo")
    if stock_ids:
        test_id = stock_ids[0]
        test_sym = sym_map.get(test_id, "?")
        P(f"  symbol: {test_sym} ({test_id})")
        for tf in ["DAILY", "WEEKLY", "MONTHLY", "QUARTERLY", "SEMIANNUAL", "YEARLY"]:
            req = HistoricalStockDataRequest(test_id, "20000101", "20991231", con)
            try:
                data = req.request(tf)
                if data:
                    last = data[-1]
                    dt = last.get("date") or last.get("period_end")
                    P(f"    {tf:<12} {len(data):>5} records (last: {dt}, close={last.get('close')})")
                else:
                    P(f"    {tf:<12} 0 records")
            except Exception as e:
                P(f"    {tf:<12} ERR: {e}")
    
    # 6. Summary
    P("\n【۶】 Final")
    P(f"  total rows: {cur.execute('SELECT COUNT(*) FROM market_data_timeframe_records').fetchone()[0]}")
    P(f"  by timeframe:")
    for r in cur.execute("SELECT timeframe, COUNT(*) FROM market_data_timeframe_records GROUP BY timeframe ORDER BY 2 DESC"):
        P(f"    {r[1]:>8}  {r[0]}")
    P(f"  elapsed: {time.time()-t_start:.0f}s")
    
    con.close()
    P(f"\n✅ B7-MULTI-TIMEFRAME COMPLETE")


if __name__ == "__main__":
    main()
