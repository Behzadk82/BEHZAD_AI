#!/usr/bin/env python3
"""B5-INDICATORS: compute SMA/EMA/RSI/MACD/BB/ATR/Stoch from real history"""
import sqlite3, sys, subprocess, json
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch5")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

# only compute last N days per stock (balance speed vs coverage)
LAST_DAYS = 200
MIN_HISTORY = 30
BATCH_INSERT = 10000

lines = []
def P(s=""):
    print(s, flush=True); lines.append(s)

P(f"═══ B5-INDICATORS — {TS} ═══")

P("\n【۰】 Process check")
r = subprocess.run(["bash","-c","ps aux 2>/dev/null | grep -E 'sqlite3|b5_' | grep -v grep | grep -v b5_indicators.py"], capture_output=True, text=True)
if r.stdout.strip(): P(r.stdout); sys.exit("STOP")
P("  ✓")

P("\n【۱】 Connect")
con = sqlite3.connect(str(MAIN), timeout=120)
con.execute("PRAGMA journal_mode=WAL")
con.execute("PRAGMA synchronous=NORMAL")
con.execute("PRAGMA busy_timeout=60000")
con.row_factory = sqlite3.Row
cur = con.cursor()

# ۲. Probe schema of indicator tables
P("\n【۲】 Schema")
for t in ["indicator_definitions","indicator_values","indicator_value_outputs","indicator_calculation_runs"]:
    cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})").fetchall()]
    n = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    P(f"  {t} ({n} rows):")
    P(f"    {cols}")
    # sample
    if n > 0:
        s = cur.execute(f"SELECT * FROM {t} LIMIT 2").fetchone()
        if s: P(f"    sample: {dict(s)}")

# ۳. Auto-detect storage target
P("\n【۳】 Storage target detection")
target = None
vcols = [c[1] for c in cur.execute("PRAGMA table_info(indicator_values)").fetchall()]
if "instrument_id" in vcols and ("indicator_code" in vcols or "indicator_id" in vcols) and "date" in vcols or "trade_date" in vcols:
    target = "indicator_values"
    P(f"  → using indicator_values")
elif "instrument_id" in [c[1] for c in cur.execute("PRAGMA table_info(indicator_value_outputs)").fetchall()]:
    target = "indicator_value_outputs"
    P(f"  → using indicator_value_outputs")

if not target:
    P("  ✗ هیچ جدول سازگاری یافت نشد — نیاز به schema جدید (توقف)")
    P(f"  indicator_values cols: {vcols}")
    sys.exit("Need schema change → user approval required")

# columns in target
tcols = [c[1] for c in cur.execute(f"PRAGMA table_info({target})").fetchall()]
P(f"  target cols: {tcols}")

# Determine column names
inst_col = "instrument_id"
date_col = "trade_date" if "trade_date" in tcols else "date" if "date" in tcols else None
code_col = "indicator_code" if "indicator_code" in tcols else "indicator_id" if "indicator_id" in tcols else None
val_col = "value" if "value" in tcols else "output_value" if "output_value" in tcols else None

if not all([date_col, code_col, val_col]):
    P(f"  ✗ ستون‌های الزامی ناقص: date={date_col} code={code_col} value={val_col}")
    P(f"  همه ستون‌ها: {tcols}")
    sys.exit("Schema mismatch")

P(f"  → inst={inst_col}, date={date_col}, code={code_col}, value={val_col}")

# ۴. Choose stocks (سهام واقعی با داده کافی)
P("\n【۴】 Stock selection")
stocks = cur.execute("""
    SELECT h.instrument_id, COUNT(*) as n
    FROM market_history_records h
    INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
    WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
      AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
    GROUP BY h.instrument_id
    HAVING n >= ?
    ORDER BY n DESC
""", (MIN_HISTORY,)).fetchall()
P(f"  stocks with >={MIN_HISTORY} history: {len(stocks)}")

# ۵. Indicator formulas (numpy, no pandas)
def sma(x, n):
    if len(x) < n: return np.full(len(x), np.nan)
    out = np.full(len(x), np.nan)
    cs = np.cumsum(x)
    out[n-1:] = (cs[n-1:] - np.concatenate([[0], cs[:-n]])) / n
    return out

def ema(x, n):
    if len(x) < n: return np.full(len(x), np.nan)
    alpha = 2.0 / (n + 1)
    out = np.empty(len(x))
    out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = alpha * x[i] + (1 - alpha) * out[i-1]
    out[:n-1] = np.nan
    return out

def rsi(close, n=14):
    if len(close) < n+1: return np.full(len(close), np.nan)
    d = np.diff(close)
    gains = np.where(d > 0, d, 0.0)
    losses = np.where(d < 0, -d, 0.0)
    ag = np.convolve(gains, np.ones(n)/n, mode='valid')
    al = np.convolve(losses, np.ones(n)/n, mode='valid')
    rs = ag / (al + 1e-12)
    out = np.empty(len(close))
    out[:n] = np.nan
    out[n:] = 100 - (100/(1+rs))
    return out

def atr(high, low, close, n=14):
    if len(close) < n+1: return np.full(len(close), np.nan)
    tr = np.maximum.reduce([high[1:]-low[1:], np.abs(high[1:]-close[:-1]), np.abs(low[1:]-close[:-1])])
    tr = np.concatenate([[high[0]-low[0]], tr])
    out = np.full(len(close), np.nan)
    out[n:] = np.convolve(tr, np.ones(n)/n, mode='valid')[n-1:]
    return out

def macd(close, fast=12, slow=26, sig=9):
    if len(close) < slow+sig: return np.full(len(close), np.nan), np.full(len(close), np.nan), np.full(len(close), np.nan)
    ema_f = ema(close, fast)
    ema_s = ema(close, slow)
    line = ema_f - ema_s
    signal = ema(line, sig)
    hist = line - signal
    return line, signal, hist

def bollinger(close, n=20, k=2):
    if len(close) < n: return np.full(len(close), np.nan), np.full(len(close), np.nan), np.full(len(close), np.nan)
    mid = sma(close, n)
    std = np.full(len(close), np.nan)
    for i in range(n-1, len(close)):
        std[i] = np.std(close[i-n+1:i+1])
    up = mid + k * std
    lo = mid - k * std
    return mid, up, lo

def stoch(high, low, close, k_n=14, k_smooth=3, d_n=3):
    if len(close) < k_n + k_smooth: return np.full(len(close), np.nan), np.full(len(close), np.nan)
    k = np.full(len(close), np.nan)
    for i in range(k_n-1, len(close)):
        hh = high[i-k_n+1:i+1].max()
        ll = low[i-k_n+1:i+1].min()
        if hh != ll:
            k[i] = 100 * (close[i] - ll) / (hh - ll)
    d = sma(k, d_n) if k_smooth == 0 else sma(sma(k, k_smooth), d_n)
    return k, d

# ۶. Process each stock
P(f"\n【۶】 Computing for {len(stocks)} stocks (last {LAST_DAYS} days each)")
insert_cols = [inst_col, date_col, code_col, val_col]
# add optional cols if exist
for opt in ["source_id", "calculation_run_id", "run_id", "computed_at"]:
    if opt in tcols:
        insert_cols.append(opt)

ins_sql_cols = ",".join(insert_cols)
ins_ph = ",".join(["?"]*len(insert_cols))

total_rows = 0
total_values = 0
failed = 0
processed = 0

for idx, s in enumerate(stocks):
    iid = s["instrument_id"]
    try:
        rows = cur.execute(f"""
            SELECT source_date_raw as d, open_price, high_price, low_price, close_price, volume
            FROM market_history_records
            WHERE instrument_id = ? AND volume > 0
            ORDER BY source_date_raw DESC LIMIT ?
        """, (iid, LAST_DAYS)).fetchall()
        if len(rows) < MIN_HISTORY:
            continue
        
        # Reverse to chronological
        rows = list(reversed(rows))
        dates = [r["d"] for r in rows]
        opens = np.array([r["open_price"] or 0 for r in rows], dtype=float)
        highs = np.array([r["high_price"] or 0 for r in rows], dtype=float)
        lows = np.array([r["low_price"] or 0 for r in rows], dtype=float)
        closes = np.array([r["close_price"] or 0 for r in rows], dtype=float)
        volumes = np.array([r["volume"] or 0 for r in rows], dtype=float)

        # Compute all indicators
        ind = {}
        ind["SMA_5"] = sma(closes, 5)
        ind["SMA_10"] = sma(closes, 10)
        ind["SMA_20"] = sma(closes, 20)
        ind["SMA_50"] = sma(closes, 50)
        ind["SMA_100"] = sma(closes, 100)
        ind["SMA_200"] = sma(closes, 200)
        ind["EMA_12"] = ema(closes, 12)
        ind["EMA_26"] = ema(closes, 26)
        ind["RSI_14"] = rsi(closes, 14)
        ind["ATR_14"] = atr(highs, lows, closes, 14)
        ml, ms, mh = macd(closes)
        ind["MACD_LINE"] = ml
        ind["MACD_SIGNAL"] = ms
        ind["MACD_HIST"] = mh
        bm, bu, bl = bollinger(closes)
        ind["BB_MID"] = bm
        ind["BB_UP"] = bu
        ind["BB_LOW"] = bl
        sk, sd = stoch(highs, lows, closes)
        ind["STOCH_K"] = sk
        ind["STOCH_D"] = sd
        ind["VOL_MA_20"] = sma(volumes, 20)

        # Build insert rows
        batch_rows = []
        for code, values in ind.items():
            for i, d in enumerate(dates):
                v = values[i]
                if np.isnan(v): continue
                row = [iid, d, code, float(v)]
                # optional columns
                for opt in insert_cols[4:]:
                    if opt == "source_id": row.append("indicator_engine")
                    elif opt == "computed_at": row.append(datetime.now().isoformat())
                    elif opt in ("calculation_run_id","run_id"): row.append(None)
                    else: row.append(None)
                batch_rows.append(row)

        if batch_rows:
            cur.executemany(f"INSERT INTO {target} ({ins_sql_cols}) VALUES ({ins_ph})", batch_rows)
            total_rows += len(batch_rows)
            total_values += 1
            processed += 1

        if (idx + 1) % 50 == 0:
            con.commit()
            P(f"  {idx+1}/{len(stocks)}: stocks_ok={processed} values={total_rows}")

    except Exception as e:
        failed += 1
        if failed <= 3:
            P(f"  ERROR {iid}: {e}")

con.commit()

P("\n【۷】 Report")
P(f"  stocks processed: {processed}")
P(f"  stocks failed:    {failed}")
P(f"  total values inserted: {total_rows}")
P(f"  avg per stock: {total_rows/max(1,processed):.0f}")
P(f"  indicator types: 18")
P(f"  rows in {target}: {cur.execute(f'SELECT COUNT(*) FROM {target}').fetchone()[0]}")

P("\n  sample values:")
for r in cur.execute(f"SELECT * FROM {target} ORDER BY 1 DESC LIMIT 5").fetchall():
    P(f"    {dict(r)}")

P("\n  توزیع بر اساس indicator_code:")
for r in cur.execute(f"SELECT {code_col}, COUNT(*) FROM {target} GROUP BY {code_col} ORDER BY 2 DESC LIMIT 25").fetchall():
    P(f"    {r[1]:>10}  {r[0]}")

con.commit(); con.close()

sha_main = subprocess.run(["sha256sum", str(MAIN)], capture_output=True, text=True).stdout.split()[0]
P(f"\n  SHA main: {sha_main}")

(OUT / f"b5_report_{TS}.txt").write_text("\n".join(lines))
P(f"\n✅ B5-INDICATORS COMPLETE")
P(f"  {processed} stocks × 18 indicators")
P(f"  {total_rows} values stored")
