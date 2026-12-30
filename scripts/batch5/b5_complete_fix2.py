#!/usr/bin/env python3
"""B5-FIX2: rebuild indicator runs با calculated_at میکروثانیه — همه ۴۸۷۰ ردیف افتاده برمی‌گردند"""
import sqlite3, sys, subprocess, json, hashlib, os
import numpy as np
from pathlib import Path
from datetime import datetime

MAIN = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch5")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
LAST_DAYS = 200
MIN_HISTORY = 30

lines = []
def P(s=""): print(s, flush=True); lines.append(s)

P(f"═══ B5-FIX2 — {TS} ═══")

# Process check
my_pid = os.getpid()
r = subprocess.run(["pgrep", "-af", "b5_complete"], capture_output=True, text=True)
for ln in r.stdout.strip().split("\n"):
    if ln and "b5_" in ln and str(my_pid) not in ln.split()[0]:
        P(ln); sys.exit("STOP")

con = sqlite3.connect(MAIN, timeout=120)
con.execute("PRAGMA journal_mode=WAL")
con.execute("PRAGMA synchronous=NORMAL")
con.execute("PRAGMA busy_timeout=60000")
con.row_factory = sqlite3.Row
cur = con.cursor()

# ─── ۱. بررسی exact index structure
P("\n【۱】 Index exact structure")
for i in cur.execute("PRAGMA index_list(indicator_calculation_runs)").fetchall():
    P(f"  idx={i[1]} unique={i[2]} origin={i[3]}")
    for c in cur.execute(f"PRAGMA index_info({i[1]})").fetchall():
        P(f"    col[{c[0]}]={c[2]}")
# CREATE TABLE SQL
ct = cur.execute("SELECT sql FROM sqlite_master WHERE name='indicator_calculation_runs'").fetchone()
if ct: P(f"\n  CREATE: {ct[0][:500]}")

# ─── ۲. شمارش فعلی + دلیل
P("\n【۲】 Current state")
n_before = cur.execute("SELECT COUNT(*) FROM indicator_calculation_runs").fetchone()[0]
P(f"  total: {n_before}")
P(f"  توزیع فعلی:")
for r in cur.execute("""
    SELECT SUBSTR(calculation_key, 1, INSTR(calculation_key || '_', '_') - 1) as pref, COUNT(*)
    FROM indicator_calculation_runs GROUP BY pref ORDER BY 2 DESC
"""):
    P(f"    {r[1]:>6}  {r[0]}")

# ─── ۳. تعیین IND
P("\n【۳】 Indicator IDs")
defs = cur.execute("SELECT indicator_id FROM indicator_definitions ORDER BY indicator_id").fetchall()
def find_id(substrs):
    for r in defs:
        for s in substrs:
            if s.lower() in (r["indicator_id"] or "").lower():
                return r["indicator_id"]
    return None
IND = {
    "SMA":    find_id(["IND-SMA"]),
    "EMA":    find_id(["IND-EMA", "IND-DEMA"]),
    "RSI":    find_id(["IND-RSI", "CONNORS_RSI"]),
    "ATR":    find_id(["IND-ATR", "ALPHATREND"]),
    "MACD":   find_id(["IND-MACD", "IMPULSE_MACD"]),
    "BB":     find_id(["IND-BOLLINGER"]),
    "STOCH":  find_id(["IND-STOCHASTIC"]),
    "VOL_MA": find_id(["IND-VOLUME_SMA", "VOL_MA"]),
}
for k, v in IND.items(): P(f"  {k:<10} → {v}")

# ─── ۴. Formulas
def sma(x, n):
    if len(x) < n: return np.full(len(x), np.nan)
    o = np.full(len(x), np.nan); cs = np.cumsum(x)
    o[n-1:] = (cs[n-1:] - np.concatenate([[0], cs[:-n]])) / n
    return o

def ema(x, n):
    if len(x) < n: return np.full(len(x), np.nan)
    a = 2.0/(n+1); o = np.empty(len(x)); o[0] = x[0]
    for i in range(1, len(x)): o[i] = a*x[i] + (1-a)*o[i-1]
    o[:n-1] = np.nan; return o

def rsi(c, n=14):
    if len(c) < n+1: return np.full(len(c), np.nan)
    d = np.diff(c); g = np.where(d>0,d,0.0); l = np.where(d<0,-d,0.0)
    ag = np.convolve(g, np.ones(n)/n, mode='valid')
    al = np.convolve(l, np.ones(n)/n, mode='valid')
    rs = ag/(al+1e-12); o = np.full(len(c), np.nan)
    o[n:] = 100 - 100/(1+rs); return o

def atr(h, l, c, n=14):
    if len(c) < n+1: return np.full(len(c), np.nan)
    tr = np.maximum.reduce([h[1:]-l[1:], np.abs(h[1:]-c[:-1]), np.abs(l[1:]-c[:-1])])
    tr = np.concatenate([[h[0]-l[0]], tr])
    o = np.full(len(c), np.nan)
    if len(tr) >= n:
        sm = np.convolve(tr, np.ones(n)/n, mode='valid')
        o[n-1:] = sm[:len(o)-n+1]
    return o

def macd(c, f=12, s=26, sg=9):
    ef, es = ema(c, f), ema(c, s)
    line = ef - es; signal = ema(line, sg); hist = line - signal
    return line, signal, hist

def boll(c, n=20, k=2):
    mid = sma(c, n); std = np.full(len(c), np.nan)
    for i in range(n-1, len(c)): std[i] = np.std(c[i-n+1:i+1])
    return mid, mid + k*std, mid - k*std

def stoch(h, l, c, kn=14, dn=3):
    k = np.full(len(c), np.nan)
    for i in range(kn-1, len(c)):
        hh = h[i-kn+1:i+1].max(); ll = l[i-kn+1:i+1].min()
        if hh != ll: k[i] = 100 * (c[i] - ll) / (hh - ll)
    return k, sma(k, dn)

# ─── ۵. Stocks
P("\n【۴】 Stocks")
stocks = cur.execute("""
    SELECT h.instrument_id, MAX(i.symbol) as symbol
    FROM market_history_records h
    INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
    LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
    WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
      AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
      AND h.volume > 0
    GROUP BY h.instrument_id HAVING COUNT(*) >= ?
""", (MIN_HISTORY,)).fetchall()
P(f"  stocks: {len(stocks)}")

# ─── ۶. DELETE همه (clean rebuild)
P(f"\n【۵】 DELETE {n_before} rows (clean rebuild)")
cur.execute("DELETE FROM indicator_calculation_runs")
con.commit()

# ─── ۷. Emit + store
RUN_COLS = "instrument_id, symbol, reference_id, calculation_key, parameters_json, input_hash, result_json, calculated_at, quality_status"
RUN_PH = "?, ?, ?, ?, ?, ?, ?, ?, ?"   # calculated_at از Python

def to_pairs(dates, vals):
    return [{"date": d, "value": round(float(v), 6)} for d, v in zip(dates, vals) if not np.isnan(v)]

def store(iid, sym, key, params, ihash, rjson, ts):
    ref = f"{iid}:{key}"
    try:
        cur.execute(f"INSERT INTO indicator_calculation_runs ({RUN_COLS}) VALUES ({RUN_PH})",
                    (iid, sym or "", ref, key, params, ihash, rjson, ts, "complete"))
        return True
    except Exception as e:
        if e != getattr(store, "_last_err", None):
            P(f"  STORE ERR: {e}")
            P(f"    iid={iid} key={key} ts={ts}")
            store._last_err = e
        return False

P("\n【۶】 Computing + INSERT with microsecond timestamp...")
total_runs = 0; total_points = 0

for idx, s in enumerate(stocks):
    iid = s["instrument_id"]; sym = s["symbol"] or ""
    try:
        rows = cur.execute("""
            SELECT source_date_raw as d, high_price, low_price, close_price, volume
            FROM market_history_records
            WHERE instrument_id = ? AND volume > 0
            ORDER BY source_date_raw ASC
        """, (iid,)).fetchall()
        if len(rows) < MIN_HISTORY: continue
        rows = rows[-LAST_DAYS:]
        dates = [r["d"] for r in rows]
        highs  = np.array([r["high_price"]  or 0 for r in rows], dtype=float)
        lows   = np.array([r["low_price"]   or 0 for r in rows], dtype=float)
        closes = np.array([r["close_price"] or 0 for r in rows], dtype=float)
        vols   = np.array([r["volume"]      or 0 for r in rows], dtype=float)

        chash = hashlib.sha256(",".join(f"{x:.4f}" for x in closes).encode()).hexdigest()
        vhash = hashlib.sha256(",".join(f"{x:.0f}" for x in vols).encode()).hexdigest()

        # هر emit یک timestamp متفاوت می‌گیرد
        def emit(key, params, ih, vals):
            r = to_pairs(dates, vals)
            if not r: return 0
            ts = datetime.now().isoformat(timespec="microseconds")  # unique per call
            if store(iid, sym, key, params, ih, json.dumps(r, ensure_ascii=False), ts):
                return len(r)
            return 0

        def bump(n):
            nonlocal total_runs, total_points
            if n:
                total_runs += 1; total_points += n

        if IND["SMA"]:
            for p in [5,10,20,50,100,200]:
                bump(emit(f"SMA_{p}_1d", json.dumps({"period": p}), chash, sma(closes, p)))
        if IND["EMA"]:
            for p in [12,26]:
                bump(emit(f"EMA_{p}_1d", json.dumps({"period": p}), chash, ema(closes, p)))
        if IND["RSI"]:
            bump(emit("RSI_14_1d", json.dumps({"period": 14}), chash, rsi(closes, 14)))
        if IND["ATR"]:
            bump(emit("ATR_14_1d", json.dumps({"period": 14}), chash, atr(highs, lows, closes, 14)))
        if IND["MACD"]:
            l, sg, hh = macd(closes)
            for nm, v in [("line", l), ("signal", sg), ("hist", hh)]:
                bump(emit(f"MACD_{nm}_12_26_9_1d", json.dumps({"fast":12,"slow":26,"signal":9}), chash, v))
        if IND["BB"]:
            md, up, lo = boll(closes)
            for nm, v in [("mid", md), ("up", up), ("low", lo)]:
                bump(emit(f"BB_{nm}_20_2_1d", json.dumps({"period":20,"stddev":2}), chash, v))
        if IND["STOCH"]:
            kk, dd = stoch(highs, lows, closes, 14, 3)
            for nm, v in [("k", kk), ("d", dd)]:
                bump(emit(f"STOCH_{nm}_14_3_1d", json.dumps({"k_period":14,"d_period":3}), chash, v))
        if IND["VOL_MA"]:
            bump(emit("VOL_MA_20_1d", json.dumps({"period": 20}), vhash, sma(vols, 20)))

        if (idx + 1) % 200 == 0:
            con.commit()
            P(f"  {idx+1}/{len(stocks)} runs={total_runs} points={total_points}")
    except Exception as e:
        P(f"  ERR {sym}: {e}")

con.commit()

# ─── ۸. Report
P(f"\n【۷】 Report")
P(f"  runs: {total_runs}")
P(f"  points: {total_points}")
P(f"  table: {cur.execute('SELECT COUNT(*) FROM indicator_calculation_runs').fetchone()[0]}")

P("\n  توزیع جدید (prefix):")
for r in cur.execute("""
    SELECT SUBSTR(calculation_key, 1, INSTR(calculation_key || '_', '_') - 1) as pref, COUNT(*)
    FROM indicator_calculation_runs GROUP BY pref ORDER BY 2 DESC
"""):
    P(f"    {r[1]:>6}  {r[0]}")

P("\n  انتظار:")
P(f"    SMA: ۶×۱۲۰۵ = ~۷۲۳۰ (کمی کمتر برای سهام <۲۰۰ روز)")
P(f"    MACD: ۳×۱۲۰۵ = ~۳۶۱۵")
P(f"    STOCH: ۲×۱۲۰۵ = ~۲۴۱۰")

P("\n  نمونه:")
for r in cur.execute("SELECT symbol, calculation_key, LENGTH(result_json) as l FROM indicator_calculation_runs LIMIT 5"):
    P(f"    {r['symbol']:<15} {r['calculation_key']:<25} {r['l']} bytes")

con.close()

sha_main = subprocess.run(["sha256sum", MAIN], capture_output=True, text=True).stdout.split()[0]
P(f"\n  SHA main: {sha_main}")

(OUT / f"b5fix2_report_{TS}.txt").write_text("\n".join(lines))
P(f"\n✅ B5-FIX2 complete")
