#!/usr/bin/env python3
"""B5-FIX4: rebuild MACD+STOCH with pandas (fix NaN propagation)"""
import sqlite3, sys, subprocess, json, hashlib, os
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime

MAIN = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch5")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

lines = []
def P(s=""): print(s, flush=True); lines.append(s)

def sma_pd(x, n):
    return pd.Series(x, dtype=float).rolling(n, min_periods=n).mean().values

def macd_pd(closes):
    s = pd.Series(closes, dtype=float)
    e12 = s.ewm(span=12, adjust=False, min_periods=12).mean()
    e26 = s.ewm(span=26, adjust=False, min_periods=26).mean()
    line = (e12 - e26).values
    signal = pd.Series(line).ewm(span=9, adjust=False, min_periods=9).mean().values
    hist = line - signal
    return line, signal, hist

def stoch_pd(highs, lows, closes, kn=14, dn=3):
    k = np.full(len(closes), np.nan)
    for i in range(kn-1, len(closes)):
        hh = highs[i-kn+1:i+1].max()
        ll = lows[i-kn+1:i+1].min()
        if hh != ll:
            k[i] = 100.0 * (closes[i] - ll) / (hh - ll)
    return k, sma_pd(k, dn)


def main():
    P(f"═══ B5-FIX4 — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b5_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b5_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(MAIN, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA busy_timeout=60000")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # Delete old MACD/STOCH
    P("\n【۱】 Delete old MACD/STOCH")
    n_macd = cur.execute("SELECT COUNT(*) FROM indicator_calculation_runs WHERE calculation_key LIKE 'MACD_%'").fetchone()[0]
    n_stoch = cur.execute("SELECT COUNT(*) FROM indicator_calculation_runs WHERE calculation_key LIKE 'STOCH_%'").fetchone()[0]
    P(f"  MACD={n_macd}  STOCH={n_stoch}")
    cur.execute("DELETE FROM indicator_calculation_runs WHERE calculation_key LIKE 'MACD_%' OR calculation_key LIKE 'STOCH_%'")
    con.commit()

    # Stocks
    P("\n【۲】 Stocks")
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
    P(f"  stocks: {len(stocks)}")

    RUN_COLS = "instrument_id, symbol, reference_id, calculation_key, parameters_json, input_hash, result_json, calculated_at, quality_status"
    RUN_PH = "?, ?, ?, ?, ?, ?, ?, ?, ?"
    err_state = {"last": None, "count": 0}

    def store(iid, sym, key, params, ihash, rjson, ts):
        try:
            cur.execute(f"INSERT INTO indicator_calculation_runs ({RUN_COLS}) VALUES ({RUN_PH})",
                       (iid, sym or "", f"{iid}:{key}", key, params, ihash, rjson, ts, "complete"))
            return True
        except Exception as e:
            if err_state["last"] != str(e):
                P(f"  STORE ERR: {e}")
                err_state["last"] = str(e)
            err_state["count"] += 1
            return False

    total_runs = 0
    total_points = 0

    P("\n【۳】 Computing...")
    for idx, s in enumerate(stocks):
        iid = s["instrument_id"]; sym = s["symbol"] or ""
        try:
            rows = cur.execute("""
                SELECT source_date_raw as d, high_price, low_price, close_price
                FROM market_history_records
                WHERE instrument_id = ? AND volume > 0
                ORDER BY source_date_raw ASC
            """, (iid,)).fetchall()
            if len(rows) < 30: continue
            rows = rows[-200:]
            dates = [r["d"] for r in rows]
            highs = np.array([r["high_price"] or 0 for r in rows], dtype=float)
            lows = np.array([r["low_price"] or 0 for r in rows], dtype=float)
            closes = np.array([r["close_price"] or 0 for r in rows], dtype=float)
            chash = hashlib.sha256(",".join(f"{x:.4f}" for x in closes).encode()).hexdigest()

            # MACD
            line, signal, hist = macd_pd(closes)
            for nm, v in [("line", line), ("signal", signal), ("hist", hist)]:
                pairs = [{"date": d, "value": round(float(x), 6)} for d, x in zip(dates, v) if not np.isnan(x)]
                if pairs:
                    key = f"MACD_{nm}_12_26_9_1d"
                    ts = datetime.now().isoformat(timespec="microseconds")
                    if store(iid, sym, key, json.dumps({"fast":12,"slow":26,"signal":9}), chash, json.dumps(pairs, ensure_ascii=False), ts):
                        total_runs += 1; total_points += len(pairs)

            # STOCH
            k, dd = stoch_pd(highs, lows, closes, 14, 3)
            for nm, v in [("k", k), ("d", dd)]:
                pairs = [{"date": dt, "value": round(float(x), 6)} for dt, x in zip(dates, v) if not np.isnan(x)]
                if pairs:
                    key = f"STOCH_{nm}_14_3_1d"
                    ts = datetime.now().isoformat(timespec="microseconds")
                    if store(iid, sym, key, json.dumps({"k_period":14,"d_period":3}), chash, json.dumps(pairs, ensure_ascii=False), ts):
                        total_runs += 1; total_points += len(pairs)

            if (idx + 1) % 200 == 0:
                con.commit()
                P(f"  {idx+1}/{len(stocks)} runs={total_runs} points={total_points} errs={err_state['count']}")
        except Exception as e:
            P(f"  ERR {sym}: {e}")

    con.commit()

    P(f"\n【۴】 Report")
    P(f"  runs added:   {total_runs}")
    P(f"  points added: {total_points}")
    P(f"  store errors: {err_state['count']}")
    P(f"  table total:  {cur.execute('SELECT COUNT(*) FROM indicator_calculation_runs').fetchone()[0]}")

    P("\n  توزیع جدید:")
    for r in cur.execute("""
        SELECT SUBSTR(calculation_key, 1, INSTR(calculation_key || '_', '_') - 1) as pref, COUNT(*)
        FROM indicator_calculation_runs GROUP BY pref ORDER BY 2 DESC
    """):
        P(f"    {r[1]:>6}  {r[0]}")

    P("\n  نمونه MACD_signal:")
    for r in cur.execute("SELECT symbol, calculation_key, LENGTH(result_json) as l FROM indicator_calculation_runs WHERE calculation_key LIKE 'MACD_signal%' LIMIT 3"):
        P(f"    {r['symbol']:<15} {r['calculation_key']:<25} {r['l']}b")
    P("\n  نمونه STOCH_d:")
    for r in cur.execute("SELECT symbol, calculation_key, LENGTH(result_json) as l FROM indicator_calculation_runs WHERE calculation_key LIKE 'STOCH_d%' LIMIT 3"):
        P(f"    {r['symbol']:<15} {r['calculation_key']:<25} {r['l']}b")

    con.close()
    sha = subprocess.run(["sha256sum", MAIN], capture_output=True, text=True).stdout.split()[0]
    P(f"\n  SHA: {sha}")
    (OUT / f"b5fix4_report_{TS}.txt").write_text("\n".join(lines))
    P(f"\n✅ B5-FIX4 complete")


if __name__ == "__main__":
    main()
