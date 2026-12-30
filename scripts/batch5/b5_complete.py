#!/usr/bin/env python3
"""B5-COMPLETE: indicators → indicator_calculation_runs.result_json (full dates)"""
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

P(f"═══ B5-COMPLETE — {TS} ═══")

# Process check
my_pid = os.getpid()
r = subprocess.run(["pgrep", "-af", "b5_complete"], capture_output=True, text=True)
for ln in r.stdout.strip().split("\n"):
    if ln and "b5_complete.py" in ln and str(my_pid) not in ln.split()[0]:
        P(ln); sys.exit("STOP: another instance")
P("  process: ✓")

con = sqlite3.connect(MAIN, timeout=120)
con.execute("PRAGMA journal_mode=WAL")
con.execute("PRAGMA synchronous=NORMAL")
con.execute("PRAGMA busy_timeout=60000")
con.execute("PRAGMA temp_store=MEMORY")
con.execute("PRAGMA cache_size=-100000")
con.row_factory = sqlite3.Row
cur = con.cursor()

# ─── ۱. Schema check
P("\n【۱】 Schema check")
for c in cur.execute("PRAGMA table_info(indicator_calculation_runs)").fetchall():
    nn = "NOT NULL" if c["notnull"] else "null"
    df = f"default={c['dflt_value']}" if c["dflt_value"] is not None else ""
    pk = "PK" if c["pk"] else ""
    P(f"  {c['name']:<20} {c['type']:<10} {nn} {df} {pk}")

# Indexes
for i in cur.execute("PRAGMA index_list(indicator_calculation_runs)").fetchall():
    icols = [c[2] for c in cur.execute(f"PRAGMA index_info({i[1]})").fetchall()]
    P(f"  idx {i[1]} unique={i[2]} cols={icols}")

# ─── ۲. Available indicator definitions
P("\n【۲】 Definitions")
defs = cur.execute("SELECT indicator_id, name, category FROM indicator_definitions ORDER BY indicator_id").fetchall()
P(f"  total: {len(defs)}")

def find_id(substrs):
    for r in defs:
        for s in substrs:
            if s.lower() in (r["indicator_id"] or "").lower() or s.lower() in (r["name"] or "").lower():
                return r["indicator_id"]
    return None

IND = {
    "SMA": find_id(["SMA"]),
    "EMA": find_id(["EMA"]),
    "RSI": find_id(["RSI"]),
    "ATR": find_id(["ATR"]),
    "MACD": find_id(["MACD"]),
    "BB": find_id(["BOLL", "BBAND", "BB_"]),
    "STOCH": find_id(["STOCH"]),
    "VOL_MA": find_id(["VOL_MA", "VOLUME_SMA", "VOL_SMA", "VOLUME_MA"]),
}
for k, v in IND.items():
    P(f"  {k:<10} → {v or '(missing)'}")

# Create missing
NEW = {
    "SMA":   ("IND-SMA", "SMA", "trend", '["close"]', '["period"]'),
    "EMA":   ("IND-EMA", "EMA", "trend", '["close"]', '["period"]'),
    "RSI":   ("IND-RSI", "RSI", "momentum", '["close"]', '["period"]'),
    "ATR":   ("IND-ATR", "ATR", "volatility", '["high","low","close"]', '["period"]'),
    "MACD":  ("IND-MACD", "MACD", "trend", '["close"]', '["fast","slow","signal"]'),
    "BB":    ("IND-BOLLINGER", "Bollinger Bands", "volatility", '["close"]', '["period","stddev"]'),
    "STOCH": ("IND-STOCHASTIC", "Stochastic", "momentum", '["high","low","close"]', '["k_period","d_period"]'),
    "VOL_MA":("IND-VOLUME_MA", "Volume MA", "volume", '["volume"]', '["period"]'),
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

# ─── ۳. Indicator formulas
def sma(x, n):
    if len(x) < n: return np.full(len(x), np.nan)
    out = np.full(len(x), np.nan)
    cs = np.cumsum(x)
    out[n-1:] = (cs[n-1:] - np.concatenate([[0], cs[:-n]])) / n
    return out

def ema(x, n):
    if len(x) < n: return np.full(len(x), np.nan)
    a = 2.0 / (n + 1)
    out = np.empty(len(x)); out[0] = x[0]
    for i in range(1, len(x)): out[i] = a * x[i] + (1-a) * out[i-1]
    out[:n-1] = np.nan
    return out

def rsi(close, n=14):
    if len(close) < n+1: return np.full(len(close), np.nan)
    d = np.diff(close)
    g = np.where(d > 0, d, 0.0); l = np.where(d < 0, -d, 0.0)
    ag = np.convolve(g, np.ones(n)/n, mode='valid')
    al = np.convolve(l, np.ones(n)/n, mode='valid')
    rs = ag / (al + 1e-12)
    out = np.full(len(close), np.nan)
    out[n:] = 100 - (100/(1+rs))
    return out

def atr(high, low, close, n=14):
    if len(close) < n+1: return np.full(len(close), np.nan)
    tr = np.maximum.reduce([high[1:]-low[1:], np.abs(high[1:]-close[:-1]), np.abs(low[1:]-close[:-1])])
    tr = np.concatenate([[high[0]-low[0]], tr])
    out = np.full(len(close), np.nan)
    if len(tr) >= n:
        sm = np.convolve(tr, np.ones(n)/n, mode='valid')
        out[n-1:] = sm[:len(out)-n+1]
    return out

def macd(close, f=12, s=26, sg=9):
    ef, es = ema(close, f), ema(close, s)
    line = ef - es
    signal = ema(line, sg)
    hist = line - signal
    return line, signal, hist

def bollinger(close, n=20, k=2):
    mid = sma(close, n)
    std = np.full(len(close), np.nan)
    for i in range(n-1, len(close)): std[i] = np.std(close[i-n+1:i+1])
    return mid, mid + k*std, mid - k*std

def stoch(high, low, close, kn=14, dn=3):
    k = np.full(len(close), np.nan)
    for i in range(kn-1, len(close)):
        hh = high[i-kn+1:i+1].max(); ll = low[i-kn+1:i+1].min()
        if hh != ll: k[i] = 100 * (close[i] - ll) / (hh - ll)
    return k, sma(k, dn)

# ─── ۴. Stocks
P("\n【۴】 Stocks")
stocks = cur.execute("""
    SELECT h.instrument_id, MAX(i.symbol) as symbol, COUNT(*) as n
    FROM market_history_records h
    INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
    LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
    WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
      AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
      AND h.volume > 0
    GROUP BY h.instrument_id
    HAVING COUNT(*) >= ?
""", (MIN_HISTORY,)).fetchall()
P(f"  stocks: {len(stocks)}")

# Clear old runs (idempotent)
n_old = cur.execute("SELECT COUNT(*) FROM indicator_calculation_runs").fetchone()[0]
if n_old > 0:
    P(f"  clearing old runs: {n_old}")
    cur.execute("DELETE FROM indicator_calculation_runs")
    con.commit()

# ─── ۵. Insert helper
RUN_COLS = "instrument_id, symbol, reference_id, calculation_key, parameters_json, input_hash, result_json, calculated_at, quality_status"
RUN_PH = "?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?"

def store(iid, sym, key, params, ihash, results):
    try:
        cur.execute(f"INSERT INTO indicator_calculation_runs ({RUN_COLS}) VALUES ({RUN_PH})",
                    (iid, sym or "", None, key, params, ihash, results, "complete"))
        return True
    except Exception as e:
        return False

def to_pairs(dates, vals):
    out = []
    for d, v in zip(dates, vals):
        if not np.isnan(v):
            out.append({"date": d, "value": round(float(v), 6)})
    return out

# ─── ۶. Compute
P(f"\n【۶】 Computing...")
total_runs = 0; total_points = 0; failed = 0

for idx, s in enumerate(stocks):
    iid = s["instrument_id"]; sym = s["symbol"] or ""
    try:
        rows = cur.execute("""
            SELECT source_date_raw as d, open_price, high_price, low_price, close_price, volume
            FROM market_history_records
            WHERE instrument_id = ? AND volume > 0
            ORDER BY source_date_raw ASC
        """, (iid,)).fetchall()
        if len(rows) < MIN_HISTORY: continue
        
        rows = rows[-LAST_DAYS:]
        dates = [r["d"] for r in rows]
        highs = np.array([r["high_price"] or 0 for r in rows], dtype=float)
        lows  = np.array([r["low_price"] or 0 for r in rows], dtype=float)
        closes= np.array([r["close_price"] or 0 for r in rows], dtype=float)
        vols  = np.array([r["volume"] or 0 for r in rows], dtype=float)
        
        chash = hashlib.sha256(",".join(f"{x:.4f}" for x in closes).encode()).hexdigest()
        vhash = hashlib.sha256(",".join(f"{x:.0f}" for x in vols).encode()).hexdigest()
        
        # SMA
        if IND["SMA"]:
            for p in [5, 10, 20, 50, 100, 200]:
                r = to_pairs(dates, sma(closes, p))
                if r and store(iid, sym, f"SMA_{p}_1d", json.dumps({"period": p}), chash, json.dumps(r, ensure_ascii=False)):
                    total_runs += 1; total_points += len(r)
        # EMA
        if IND["EMA"]:
            for p in [12, 26]:
                r = to_pairs(dates, ema(closes, p))
                if r and store(iid, sym, f"EMA_{p}_1d", json.dumps({"period": p}), chash, json.dumps(r, ensure_ascii=False)):
                    total_runs += 1; total_points += len(r)
        # RSI
        if IND["RSI"]:
            r = to_pairs(dates, rsi(closes, 14))
            if r and store(iid, sym, "RSI_14_1d", json.dumps({"period": 14}), chash, json.dumps(r, ensure_ascii=False)):
                total_runs += 1; total_points += len(r)
        # ATR
        if IND["ATR"]:
            r = to_pairs(dates, atr(highs, lows, closes, 14))
            if r and store(iid, sym, "ATR_14_1d", json.dumps({"period": 14}), chash, json.dumps(r, ensure_ascii=False)):
                total_runs += 1; total_points += len(r)
        # MACD
        if IND["MACD"]:
            l, sg, h = macd(closes)
            for nm, v in [("line", l), ("signal", sg), ("hist", h)]:
                r = to_pairs(dates, v)
                if r and store(iid, sym, f"MACD_{nm}_12_26_9_1d", json.dumps({"fast": 12, "slow": 26, "signal": 9}), chash, json.dumps(r, ensure_ascii=False)):
                    total_runs += 1; total_points += len(r)
        # BB
        if IND["BB"]:
            md, up, lo = bollinger(closes, 20, 2)
            for nm, v in [("mid", md), ("up", up), ("low", lo)]:
                r = to_pairs(dates, v)
                if r and store(iid, sym, f"BB_{nm}_20_2_1d", json.dumps({"period": 20, "stddev": 2}), chash, json.dumps(r, ensure_ascii=False)):
                    total_runs += 1; total_points += len(r)
        # Stoch
        if IND["STOCH"]:
            kk, dd = stoch(highs, lows, closes, 14, 3)
            for nm, v in [("k", kk), ("d", dd)]:
                r = to_pairs(dates, v)
                if r and store(iid, sym, f"STOCH_{nm}_14_3_1d", json.dumps({"k_period": 14, "d_period": 3}), chash, json.dumps(r, ensure_ascii=False)):
                    total_runs += 1; total_points += len(r)
        # VOL_MA
        if IND["VOL_MA"]:
            r = to_pairs(dates, sma(vols, 20))
            if r and store(iid, sym, "VOL_MA_20_1d", json.dumps({"period": 20}), vhash, json.dumps(r, ensure_ascii=False)):
                total_runs += 1; total_points += len(r)
        
        if (idx + 1) % 100 == 0:
            con.commit()
            P(f"  {idx+1}/{len(stocks)} runs={total_runs} points={total_points}")
    except Exception as e:
        failed += 1
        if failed <= 3: P(f"  ERR {sym}: {e}")

con.commit()

P(f"\n  runs: {total_runs}")
P(f"  points: {total_points}")
P(f"  failed: {failed}")
P(f"  table: {cur.execute('SELECT COUNT(*) FROM indicator_calculation_runs').fetchone()[0]}")

P("\n  نمونه:")
for r in cur.execute("SELECT instrument_id, symbol, calculation_key, LENGTH(result_json) as l FROM indicator_calculation_runs LIMIT 5"):
    P(f"    {r['symbol']:<15} {r['calculation_key']:<25} {r['l']} bytes")

P("\n  توزیع بر اساس prefix:")
for r in cur.execute("""
    SELECT SUBSTR(calculation_key, 1, INSTR(calculation_key || '_', '_') - 1) as pref, COUNT(*)
    FROM indicator_calculation_runs GROUP BY pref ORDER BY 2 DESC
"""):
    P(f"    {r[1]:>8}  {r[0]}")

con.close()

sha_main = subprocess.run(["sha256sum", MAIN], capture_output=True, text=True).stdout.split()[0]
P(f"\n  SHA main: {sha_main}")

(OUT / f"b5_complete_report_{TS}.txt").write_text("\n".join(lines))
P(f"\n✅ B5-COMPLETE")
P(f"  stocks: {len(stocks)}")
P(f"  runs: {total_runs}")
P(f"  points: {total_points}")
