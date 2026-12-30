#!/usr/bin/env python3
"""B10: validate + fetch ALL 12 timeframes — daily, aggregations, intraday, realtime"""
import sqlite3, sys, os, json, subprocess, urllib.request, gzip, time
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch10")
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
    except Exception as e:
        return None


class HistoricalStockDataRequest:
    SUPPORTED = ["DAILY","WEEKLY","MONTHLY","QUARTERLY","SEMIANNUAL","YEARLY",
                 "HOURLY","30MIN","15MIN","5MIN","1MIN","REALTIME"]

    def __init__(self, symbol, start_date, end_date, con):
        self.symbol = symbol
        self.start_date = start_date
        self.end_date = end_date
        self.con = con
        self.iid = self._resolve()

    def _resolve(self):
        r = self.con.execute("SELECT instrument_id FROM instruments WHERE instrument_id=?", (self.symbol,)).fetchone()
        if r: return r[0]
        r = self.con.execute("SELECT instrument_id FROM instruments WHERE symbol=?", (self.symbol,)).fetchone()
        if r: return r[0]
        raise ValueError(f"Unknown: {self.symbol}")

    def request(self, timeframe):
        if timeframe not in self.SUPPORTED:
            raise ValueError(f"Unsupported: {timeframe}")
        if timeframe == "DAILY":
            rows = self.con.execute("""
                SELECT source_date_raw,open_price,high_price,low_price,close_price,volume,value,trade_count,last_price
                FROM market_history_records WHERE instrument_id=? AND volume>0
                AND source_date_raw BETWEEN ? AND ? ORDER BY source_date_raw
            """, (self.iid, self.start_date, self.end_date)).fetchall()
            return [{"date":r[0],"open":r[1],"high":r[2],"low":r[3],"close":r[4],
                     "volume":r[5],"value":r[6],"trades":r[7],"last":r[8]} for r in rows]
        if timeframe in ["WEEKLY","MONTHLY","QUARTERLY","SEMIANNUAL","YEARLY"]:
            rows = self.con.execute("""
                SELECT period_start,period_end,open_price,high_price,low_price,close_price,volume,value,trade_count,days
                FROM market_data_timeframe_records WHERE instrument_id=? AND timeframe=?
                AND period_start >= ? AND period_end <= ? ORDER BY period_start
            """, (self.iid, timeframe, self.start_date, self.end_date)).fetchall()
            return [{"period_start":r[0],"period_end":r[1],"open":r[2],"high":r[3],"low":r[4],
                     "close":r[5],"volume":r[6],"value":r[7],"trades":r[8],"days":r[9]} for r in rows]
        if timeframe in ["HOURLY","30MIN","15MIN","5MIN","1MIN"]:
            return self._fetch_intraday(timeframe)
        if timeframe == "REALTIME":
            return self._fetch_realtime()
        return []

    def _fetch_intraday(self, timeframe):
        t_map = {"1MIN": 1, "5MIN": 5, "15MIN": 15, "30MIN": 30, "HOURLY": 60}
        t = t_map[timeframe]
        url = f"http://old.tsetmc.com/tsev2/chart/data/IntraDayPrice.aspx?i={self.iid}&t={t}"
        txt = http_get(url)
        if not txt: return []
        out = []
        for line in txt.strip().split(";"):
            parts = line.split(",")
            if len(parts) < 6: continue
            try:
                out.append({"time": parts[0].strip(), "open": float(parts[1] or 0),
                            "high": float(parts[2] or 0), "low": float(parts[3] or 0),
                            "close": float(parts[4] or 0), "volume": float(parts[5] or 0)})
            except: continue
        return out

    def _fetch_realtime(self):
        url = f"http://old.tsetmc.com/tsev2/data/instinfofast.aspx?i={self.iid}&c=57+"
        txt = http_get(url)
        if not txt: return []
        parts = txt.split(",")
        if len(parts) < 16: return []
        try:
            return [{"time": parts[0], "last_price": float(parts[1] or 0),
                     "close_price": float(parts[2] or 0), "volume": float(parts[3] or 0),
                     "trades": float(parts[4] or 0), "high": float(parts[5] or 0),
                     "low": float(parts[6] or 0), "previous_close": float(parts[7] or 0)}]
        except:
            return []


def main():
    t0 = time.time()
    P(f"═══ B10 ALL TIMEFRAMES — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b10_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b10_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # 1. Create intraday + realtime storage tables
    P("\n【۱】 Create tables")
    cur.execute("""CREATE TABLE IF NOT EXISTS market_intraday_snapshots (
        snap_id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT NOT NULL, instrument_id TEXT NOT NULL,
        timeframe TEXT NOT NULL, trade_time TEXT NOT NULL,
        open_price REAL, high_price REAL, low_price REAL, close_price REAL,
        volume REAL, source_id TEXT, fetched_at TEXT NOT NULL,
        UNIQUE(instrument_id, timeframe, trade_time))""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_intraday_sym ON market_intraday_snapshots(symbol, timeframe)")

    cur.execute("""CREATE TABLE IF NOT EXISTS market_realtime_snapshots (
        rt_id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT NOT NULL, instrument_id TEXT NOT NULL,
        last_price REAL, close_price REAL, volume REAL, trades REAL,
        high REAL, low REAL, previous_close REAL,
        source_id TEXT, fetched_at TEXT NOT NULL,
        UNIQUE(instrument_id, fetched_at))""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_rt_sym ON market_realtime_snapshots(symbol)")

    # Timeframe request log
    cur.execute("""CREATE TABLE IF NOT EXISTS timeframe_request_log (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT, instrument_id TEXT, timeframe TEXT,
        start_date TEXT, end_date TEXT, records_returned INTEGER,
        status TEXT, fetched_at TEXT)""")
    con.commit()
    P("  ✓")

    # 2. Validate all 12 timeframes on sample stock
    P("\n【۲】 Validate all 12 timeframes (sample stock)")
    sample = cur.execute("SELECT instrument_id, symbol FROM instruments WHERE symbol='خودرو'").fetchone()
    if not sample:
        sample = cur.execute("SELECT instrument_id, symbol FROM instruments WHERE instrument_type LIKE 'سهام%' LIMIT 1").fetchone()
    sample_id = sample["instrument_id"]; sample_sym = sample["symbol"]
    P(f"  sample: {sample_sym} ({sample_id})")

    req = HistoricalStockDataRequest(sample_id, "20000101", "20991231", con)
    results = {}
    for tf in HistoricalStockDataRequest.SUPPORTED:
        try:
            data = req.request(tf)
            results[tf] = len(data)
            cur.execute("""INSERT INTO timeframe_request_log
                (symbol,instrument_id,timeframe,start_date,end_date,records_returned,status,fetched_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                (sample_sym, sample_id, tf, "20000101", "20991231", len(data), "OK", datetime.now().isoformat()))
            sample_row = data[-1] if data else None
            P(f"    {tf:<12} {len(data):>7} records  sample: {str(sample_row)[:80] if sample_row else 'none'}")
        except Exception as e:
            P(f"    {tf:<12} ERR: {e}")
            results[tf] = -1
            cur.execute("""INSERT INTO timeframe_request_log
                (symbol,instrument_id,timeframe,start_date,end_date,records_returned,status,fetched_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                (sample_sym, sample_id, tf, "20000101", "20991231", 0, f"ERR: {e}", datetime.now().isoformat()))
    con.commit()

    # 3. Fetch intraday for top 20 stocks
    P("\n【۳】 Fetch intraday (5 timeframes × 20 stocks)")
    top_stocks = cur.execute("""
        SELECT h.instrument_id, MAX(i.symbol) as symbol
        FROM market_history_records h
        LEFT JOIN instruments i ON h.instrument_id=i.instrument_id
        WHERE h.source_date_raw >= '20261201' AND h.volume > 0
        GROUP BY h.instrument_id ORDER BY SUM(h.volume*h.close_price) DESC LIMIT 20
    """).fetchall()
    P(f"  stocks: {len(top_stocks)}")

    INS_ITD = "INSERT OR IGNORE INTO market_intraday_snapshots (symbol,instrument_id,timeframe,trade_time,open_price,high_price,low_price,close_price,volume,source_id,fetched_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)"
    intraday_count = 0
    intraday_failed = 0

    for s in top_stocks:
        sym = s["symbol"]; iid = s["instrument_id"]
        rq = HistoricalStockDataRequest(iid, "20000101", "20991231", con)
        for tf in ["HOURLY","30MIN","15MIN","5MIN","1MIN"]:
            try:
                data = rq.request(tf)
                if not data: continue
                ts_now = datetime.now().isoformat()
                for row in data:
                    try:
                        cur.execute(INS_ITD, (sym, iid, tf, row["time"],
                            row["open"], row["high"], row["low"], row["close"],
                            row["volume"], "tsetmc_intraday", ts_now))
                        if cur.rowcount > 0: intraday_count += 1
                    except: pass
            except Exception as e:
                intraday_failed += 1
        con.commit()
        P(f"    {sym}: 5 timeframes done ({time.time()-t0:.0f}s)")
    P(f"  intraday rows inserted: {intraday_count}, failed: {intraday_failed}")

    # 4. Fetch realtime for top 20 stocks
    P("\n【۴】 Fetch realtime (20 stocks)")
    INS_RT = "INSERT OR IGNORE INTO market_realtime_snapshots (symbol,instrument_id,last_price,close_price,volume,trades,high,low,previous_close,source_id,fetched_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)"
    rt_count = 0
    for s in top_stocks:
        sym = s["symbol"]; iid = s["instrument_id"]
        rq = HistoricalStockDataRequest(iid, "20000101", "20991231", con)
        try:
            data = rq.request("REALTIME")
            if data:
                r0 = data[0]
                cur.execute(INS_RT, (sym, iid, r0["last_price"], r0["close_price"],
                    r0["volume"], r0["trades"], r0["high"], r0["low"], r0["previous_close"],
                    "tsetmc_realtime", datetime.now().isoformat()))
                if cur.rowcount > 0: rt_count += 1
        except Exception as e:
            P(f"    {sym} RT ERR: {e}")
    con.commit()
    P(f"  realtime rows: {rt_count}")

    # 5. Report
    P("\n【۵】 Final report")
    P(f"  timeframe_request_log: {cur.execute('SELECT COUNT(*) FROM timeframe_request_log').fetchone()[0]}")
    P(f"  market_intraday_snapshots: {cur.execute('SELECT COUNT(*) FROM market_intraday_snapshots').fetchone()[0]}")
    P(f"  market_realtime_snapshots: {cur.execute('SELECT COUNT(*) FROM market_realtime_snapshots').fetchone()[0]}")

    P("\n  توزیع intraday بر اساس timeframe:")
    for r in cur.execute("SELECT timeframe, COUNT(*) FROM market_intraday_snapshots GROUP BY timeframe"):
        P(f"    {r[1]:>7}  {r[0]}")

    P("\n  نمونه realtime:")
    for r in cur.execute("SELECT symbol, last_price, close_price, volume, trades, fetched_at FROM market_realtime_snapshots LIMIT 5"):
        P(f"    {r['symbol']:<15} last={r['last_price']} close={r['close_price']} vol={r['volume']} tr={r['trades']}")

    P("\n  گزارش کامل timeframes (sample stock):")
    for r in cur.execute("SELECT timeframe, records_returned, status FROM timeframe_request_log WHERE instrument_id=?", (sample_id,)):
        P(f"    {r['timeframe']:<12} {r['records_returned']:>7}  {r['status']}")

    P(f"\n  elapsed: {time.time()-t0:.0f}s")

    # Write report
    with open(OUT / f"b10_report_{TS}.txt", "w", encoding="utf-8") as f:
        f.write(f"B10 ALL TIMEFRAMES REPORT — {TS}\n\n")
        f.write("=== Sample stock timeframes ===\n")
        for tf, n in results.items():
            f.write(f"  {tf:<12} {n:>7} records\n")
        f.write(f"\nIntraday rows: {intraday_count}\n")
        f.write(f"Realtime rows: {rt_count}\n")

    con.close()
    P(f"\n✅ B10 complete")

if __name__ == "__main__":
    main()
