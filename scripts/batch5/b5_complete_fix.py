#!/usr/bin/env python3
"""B5-COMPLETE-FIX: reference_id = f'{iid}:{key}', print errors"""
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

P(f"═══ B5-COMPLETE-FIX — {TS} ═══")

my_pid = os.getpid()
r = subprocess.run(["pgrep", "-af", "b5_complete"], capture_output=True, text=True)
for ln in r.stdout.strip().split("\n"):
    if ln and ("b5_complete" in ln) and str(my_pid) not in ln.split()[0]:
        P(ln); sys.exit("STOP: another instance")
P("  process ✓")

con = sqlite3.connect(MAIN, timeout=120)
con.execute("PRAGMA journal_mode=WAL")
con.execute("PRAGMA synchronous=NORMAL")
con.execute("PRAGMA busy_timeout=60000")
con.execute("PRAGMA temp_store=MEMORY")
con.row_factory = sqlite3.Row
cur = con.cursor()

# ─── IND
P("\n【۱】 Indicator IDs")
defs = cur.execute("SELECT indicator_id, name, category FROM indicator_definitions ORDER BY indicator_id").fetchall()

def find_id(substrs):
    for r in defs:
        for s in substrs:
            if s.lower() in (r["indicator_id"] or "").lower() or s.lower() in (r["name"] or "").lower():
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

NEW = {
    "SMA":   ("IND-SMA", "SMA", "trend", '["close"]', '["period"]'),
    "EMA":   ("IND-EMA", "EMA", "trend", '["close"]', '["period"]'),
    "RSI":   ("IND-RSI", "RSI", "momentum", '["close"]', '["period"]'),
    "ATR":   ("IND-ATR", "ATR", "volatility", '["high","low","close"]', '["period"]'),
    "MACD":  ("IND-MACD", "MACD", "trend", '["close"]', '["fast","slow","signal"]'),
    "BB":    ("IND-BOLLINGER", "Bollinger Bands", "volatility", '["close"]', '["period","stddev"]'),
    "STOCH": ("IND-STOCHASTIC", "Stochastic", "momentum", '["high","low","close"]', '["k_period","d_period"]'),
    "VOL_MA":("IND-VOLUME_SMA", "Volume SMA", "volume", '["volume"]', '["period"]'),
}
for k, (iid, label, cat, inputs, params) in NEW.items():
    if not IND[k]:
        try:
            cur.execute("""INSERT OR IGNORE INTO indicator_definitions
                (indicator_id, name, category, inputs_json, parameters_json,
                 description, version, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, '1.0.0', CURRENT_TIMESTAMP)""",
                (iid, label, cat, inputs, params, f"{label} (auto B5)"))
            IND[k] = iid
            P(f"  created: {iid}")
        except Exception as e:
            P(f"  create err {iid}: {e}")
con.commit()

# ─── Formulas
def sma(x, n):
    if len(x) < n: return np.full(len(x), np.nan)
    o = np.full(len(x), np.nan); cs = np.cumsum(x)
    o[n-1:] = (cs[n-1:] - np.concatenate([[0], cs[:-n]])) / n
    return o

def ema(x, n):
    if len(x) < n: return np.full(len(x), np.nan)
    a = 2.0 / (n + 1); o = np.empty(len(x)); o[0] = x[0]
    for i in range(1, len(x)): o[i] = a*x[i] + (1-a)*o[i-1]
    o[:n-1] = np.nan
    return o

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

# ─── Stocks
P("\n【۲】 Stocks")
stocks = cur.execute("""
    SELECT h.instrument_id, MAX(i.symbol) as symbol, COUNT(*) as n
    FROM market_history_records h
    INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
    LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
    WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
      AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
      AND h.volume > 0
    GROUP BY h.instrument_id HAVING COUNT(*) >= ?
""", (MIN_HISTORY,)).fetchall()
P(f"  stocks: {len(stocks)}")

# Clear
n_old = cur.execute("SELECT COUNT(*) FROM indicator_calculation_runs").fetchone()[0]
if n_old: P(f"  clearing old: {n_old}"); cur.execute("DELETE FROM indicator_calculation_runs"); con.commit()

# ─── Store: FIX reference_id
RUN_COLS = "instrument_id, symbol, reference_id, calculation_key, parameters_json, input_hash, result_json, calculated_at, quality_status"
RUN_PH = "?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?"
err_shown = [False]

def store(iid, sym, key, params, ihash, results_json):
    ref = f"{iid}:{key}"   # <-- FIX: NOT NULL
    try:
        cur.execute(f"INSERT INTO indicator_calculation_runs ({RUN_COLS}) VALUES ({RUN_PH})",
                    (iid, sym or "", ref, key, params, ihash, results_json, "complete"))
        return True
    except Exception as e:
        if not err_shown[0]:
            P(f"  FIRST STORE ERROR: {e}")
            P(f"    iid={iid} key={key} ref={ref}")
            err_shown[0] = True
        return False

def to_pairs(dates, vals):
    return [{"date": d, "value": round(float(v), 6)} for d, v in zip(dates, vals) if not np.isnan(v)]

# ─── Compute
P("\n【۳】 Computing...")
total_runs = 0; total_points = 0; failed = 0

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

        def emit(key, params, ih, vals):
            nonlocal_total = None
            r = to_pairs(dates, vals)
            if r and store(iid, sym, key, params, ih, json.dumps(r, ensure_ascii=False)):
                return len(r)
            return 0

        if IND["SMA"]:
            for p in [5,10,20,50,100,200]:
                n = emit(f"SMA_{p}_1d", json.dumps({"period": p}), chash, sma(closes, p))
                if n: total_runs += 1; total_points += n
        if IND["EMA"]:
            for p in [12,26]:
                n = emit(f"EMA_{p}_1d", json.dumps({"period": p}), chash, ema(closes, p))
                if n: total_runs += 1; total_points += n
        if IND["RSI"]:
            n = emit("RSI_14_1d", json.dumps({"period": 14}), chash, rsi(closes, 14))
            if n: total_runs += 1; total_points += n
        if IND["ATR"]:
            n = emit("ATR_14_1d", json.dumps({"period": 14}), chash, atr(highs, lows, closes, 14))
            if n: total_runs += 1; total_points += n
        if IND["MACD"]:
            l, sg, hh = macd(closes)
            for nm, v in [("line", l), ("signal", sg), ("hist", hh)]:
                n = emit(f"MACD_{nm}_12_26_9_1d", json.dumps({"fast":12,"slow":26,"signal":9}), chash, v)
                if n: total_runs += 1; total_points += n
        if IND["BB"]:
            md, up, lo = boll(closes)
            for nm, v in [("mid", md), ("up", up), ("low", lo)]:
                n = emit(f"BB_{nm}_20_2_1d", json.dumps({"period":20,"stddev":2}), chash, v)
                if n: total_runs += 1; total_points += n
        if IND["STOCH"]:
            kk, dd = stoch(highs, lows, closes, 14, 3)
            for nm, v in [("k", kk), ("d", dd)]:
                n = emit(f"STOCH_{nm}_14_3_1d", json.dumps({"k_period":14,"d_period":3}), chash, v)
                if n: total_runs += 1; total_points += n
        if IND["VOL_MA"]:
            n = emit("VOL_MA_20_1d", json.dumps({"period": 20}), vhash, sma(vols, 20))
            if n: total_runs += 1; total_points += n

        if (idx + 1) % 100 == 0:
            con.commit()
            P(f"  {idx+1}/{len(stocks)} runs={total_runs} points={total_points}")
    except Exception as e:
        failed += 1
        if failed <= 3: P(f"  ERR {sym}: {e}")

con.commit()

P(f"\n【۴】 Report")
P(f"  runs: {total_runs}")
P(f"  points: {total_points}")
P(f"  failed: {failed}")
P(f"  table: {cur.execute('SELECT COUNT(*) FROM indicator_calculation_runs').fetchone()[0]}")

P("\n  نمونه:")
for r in cur.execute("SELECT symbol, reference_id, calculation_key, LENGTH(result_json) as l FROM indicator_calculation_runs LIMIT 5"):
    P(f"    {r['symbol']:<15} {r['calculation_key']:<25} {r['l']} bytes")

P("\n  توزیع:")
for r in cur.execute("""
    SELECT SUBSTR(calculation_key, 1, INSTR(calculation_key || '_', '_') - 1) as pref, COUNT(*)
    FROM indicator_calculation_runs GROUP BY pref ORDER BY 2 DESC
"""):
    P(f"    {r[1]:>8}  {r[0]}")

P("\n  نمونه مقدار:")
row = cur.execute("SELECT result_json FROM indicator_calculation_runs WHERE calculation_key='RSI_14_1d' LIMIT 1").fetchone()
if row:
    arr = json.loads(row[0])
    P(f"    RSI len={len(arr)}, first={arr[0]}, last={arr[-1]}")

con.close()

sha_main = subprocess.run(["sha256sum", MAIN], capture_output=True, text=True).stdout.split()[0]
P(f"\n  SHA main: {sha_main}")

(OUT / f"b5fix_report_{TS}.txt").write_text("\n".join(lines))
P(f"\n✅ B5-FIX complete")
