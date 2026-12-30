#!/usr/bin/env python3
"""B6-COMPLETE: TA + Market Overview + Rankings"""
import sqlite3, sys, subprocess, json, hashlib, os
import numpy as np
from pathlib import Path
from datetime import datetime

MAIN = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch6")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

lines = []
def P(s=""): print(s, flush=True); lines.append(s)

def main():
    P(f"═══ B6-COMPLETE — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b6_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b6_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(MAIN, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA busy_timeout=60000")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    P("\n【۱】 Create market_overview_snapshots")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS market_overview_snapshots (
        snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_date TEXT NOT NULL,
        total_stocks INTEGER,
        advancers INTEGER, decliners INTEGER, unchanged INTEGER,
        avg_change_pct REAL, market_breadth_pct REAL,
        overbought_count INTEGER, oversold_count INTEGER,
        macd_bullish_count INTEGER, macd_bearish_count INTEGER,
        uptrend_count INTEGER, downtrend_count INTEGER,
        top_gainers_json TEXT, top_losers_json TEXT, top_volume_json TEXT,
        calculated_at TEXT NOT NULL
    )""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_mos_date ON market_overview_snapshots(snapshot_date)")
    con.commit()
    P("  ✓")

    P("\n【۲】 Load indicator indices")
    ind_by_symbol = {}
    for row in cur.execute("""
        SELECT symbol, calculation_key, result_json
        FROM indicator_calculation_runs
        WHERE calculation_key IN (
            'SMA_20_1d','SMA_50_1d','SMA_100_1d','RSI_14_1d',
            'MACD_line_12_26_9_1d','MACD_signal_12_26_9_1d','ATR_14_1d'
        )
    """):
        try:
            arr = json.loads(row["result_json"])
            ind_by_symbol.setdefault(row["symbol"], {})[row["calculation_key"]] = {x["date"]: x["value"] for x in arr}
        except: pass
    P(f"  symbols with indicators: {len(ind_by_symbol)}")

    P("\n【۳】 Stocks")
    stocks = cur.execute("""
        SELECT h.instrument_id, MAX(i.symbol) as symbol, COUNT(*) as n
        FROM market_history_records h
        INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
        LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
        WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
          AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
          AND h.volume > 0
        GROUP BY h.instrument_id HAVING COUNT(*) >= 30
    """).fetchall()
    P(f"  stocks: {len(stocks)}")

    P("\n【۴】 Computing TA signals...")
    RUN_COLS = "instrument_id, symbol, reference_id, calculation_key, parameters_json, input_hash, result_json, calculated_at, quality_status"
    RUN_PH = "?, ?, ?, ?, ?, ?, ?, ?, ?"

    n_old = cur.execute("SELECT COUNT(*) FROM indicator_calculation_runs WHERE calculation_key LIKE 'TA_%'").fetchone()[0]
    if n_old:
        P(f"  clearing old TA: {n_old}")
        cur.execute("DELETE FROM indicator_calculation_runs WHERE calculation_key LIKE 'TA_%'")
        con.commit()

    def store(iid, sym, key, params, ihash, rjson, ts):
        try:
            cur.execute(f"INSERT INTO indicator_calculation_runs ({RUN_COLS}) VALUES ({RUN_PH})",
                       (iid, sym or "", f"{iid}:{key}", key, params, ihash, rjson, ts, "complete"))
            return True
        except Exception as e:
            P(f"  STORE ERR {sym} {key}: {e}")
            return False

    market_stats = {
        "advancers": 0, "decliners": 0, "unchanged": 0,
        "overbought": 0, "oversold": 0,
        "macd_bullish": 0, "macd_bearish": 0,
        "uptrend": 0, "downtrend": 0,
        "changes": [], "gainers": [], "losers": [], "top_volume": [],
    }

    total_runs = 0
    for idx, s in enumerate(stocks):
        iid = s["instrument_id"]; sym = s["symbol"] or ""
        try:
            rows = cur.execute("""
                SELECT source_date_raw as d, high_price, low_price, close_price, volume
                FROM market_history_records
                WHERE instrument_id = ? AND volume > 0
                ORDER BY source_date_raw ASC
            """, (iid,)).fetchall()
            if len(rows) < 30: continue
            rows = rows[-200:]
            dates = [str(r["d"]) for r in rows]
            highs = np.array([r["high_price"] or 0 for r in rows], dtype=float)
            lows = np.array([r["low_price"] or 0 for r in rows], dtype=float)
            closes = np.array([r["close_price"] or 0 for r in rows], dtype=float)
            vols = np.array([r["volume"] or 0 for r in rows], dtype=float)
            dates_arr = np.array(dates)

            ind = ind_by_symbol.get(sym, {})
            sma20 = ind.get("SMA_20_1d", {})
            sma50 = ind.get("SMA_50_1d", {})
            sma100 = ind.get("SMA_100_1d", {})
            rsi14 = ind.get("RSI_14_1d", {})
            macd_l = ind.get("MACD_line_12_26_9_1d", {})
            macd_s = ind.get("MACD_signal_12_26_9_1d", {})
            atr14 = ind.get("ATR_14_1d", {})

            # SR
            sr_20 = []
            for i in range(19, len(closes)):
                sr_20.append({"date": dates_arr[i],
                              "support": round(float(lows[i-19:i+1].min()), 4),
                              "resistance": round(float(highs[i-19:i+1].max()), 4)})
            sr_50 = []
            for i in range(49, len(closes)):
                sr_50.append({"date": dates_arr[i],
                              "support": round(float(lows[i-49:i+1].min()), 4),
                              "resistance": round(float(highs[i-49:i+1].max()), 4)})

            # Trend
            trend = []
            for d in dates:
                v20 = sma20.get(d); v50 = sma50.get(d); v100 = sma100.get(d)
                if v20 is None or v50 is None: continue
                if v100 is None:
                    t = "uptrend" if v20 > v50 else "downtrend" if v20 < v50 else "sideways"
                else:
                    if v20 > v50 > v100: t = "uptrend"
                    elif v20 < v50 < v100: t = "downtrend"
                    else: t = "sideways"
                trend.append({"date": d, "value": t})

            # RSI state
            rsi_state = []
            for d in sorted(rsi14.keys()):
                v = rsi14[d]
                st = "overbought" if v >= 70 else "oversold" if v <= 30 else "neutral"
                rsi_state.append({"date": d, "value": st})

            # MACD state
            macd_state = []
            for d in sorted(macd_l.keys()):
                if d in macd_s:
                    l = macd_l[d]; s_ = macd_s[d]
                    st = "bullish" if l > s_ else "bearish" if l < s_ else "neutral"
                    macd_state.append({"date": d, "value": st})

            # Breakout
            breakout = []
            for i in range(20, len(closes)):
                mx = highs[i-20:i].max(); mn = lows[i-20:i].min()
                breakout.append({"date": dates_arr[i],
                                 "breakout": 1 if closes[i] > mx else 0,
                                 "breakdown": 1 if closes[i] < mn else 0})

            # Volatility %
            close_map = {d: c for d, c in zip(dates, closes)}
            vol_pct = []
            for d in sorted(atr14.keys()):
                c = close_map.get(d)
                if c and c > 0:
                    vol_pct.append({"date": d, "value": round(100 * atr14[d] / c, 4)})

            chash = hashlib.sha256(",".join(f"{x:.4f}" for x in closes).encode()).hexdigest()

            for key, data in [
                ("TA_SR_20_1d", sr_20),
                ("TA_SR_50_1d", sr_50),
                ("TA_TREND_1d", trend),
                ("TA_RSI_STATE_1d", rsi_state),
                ("TA_MACD_STATE_1d", macd_state),
                ("TA_BREAKOUT_20_1d", breakout),
                ("TA_VOL_PCT_1d", vol_pct),
            ]:
                if data:
                    ts = datetime.now().isoformat(timespec="microseconds")
                    if store(iid, sym, key, json.dumps({"params": "default"}), chash, json.dumps(data, ensure_ascii=False), ts):
                        total_runs += 1

            # Market stats
            chg = (closes[-1] - closes[-2]) / closes[-2] * 100 if len(closes) >= 2 and closes[-2] > 0 else 0
            market_stats["changes"].append(chg)
            if chg > 0.5: market_stats["advancers"] += 1
            elif chg < -0.5: market_stats["decliners"] += 1
            else: market_stats["unchanged"] += 1

            if rsi_state and rsi_state[-1]["value"] == "overbought": market_stats["overbought"] += 1
            if rsi_state and rsi_state[-1]["value"] == "oversold": market_stats["oversold"] += 1
            if macd_state and macd_state[-1]["value"] == "bullish": market_stats["macd_bullish"] += 1
            if macd_state and macd_state[-1]["value"] == "bearish": market_stats["macd_bearish"] += 1
            if trend and trend[-1]["value"] == "uptrend": market_stats["uptrend"] += 1
            if trend and trend[-1]["value"] == "downtrend": market_stats["downtrend"] += 1

            market_stats["gainers"].append({"symbol": sym, "change_pct": round(chg, 3), "close": float(closes[-1])})
            market_stats["losers"].append({"symbol": sym, "change_pct": round(chg, 3), "close": float(closes[-1])})
            market_stats["top_volume"].append({"symbol": sym, "volume": float(vols[-1]), "close": float(closes[-1]), "value": float(vols[-1]*closes[-1])})

            if (idx + 1) % 200 == 0:
                con.commit()
                P(f"  {idx+1}/{len(stocks)} runs={total_runs}")

        except Exception as e:
            P(f"  ERR {sym}: {e}")

    con.commit()

    P("\n【۵】 Market overview snapshot")
    if market_stats["changes"]:
        avg_change = sum(market_stats["changes"]) / len(market_stats["changes"])
        breadth = (market_stats["advancers"] / max(1, market_stats["advancers"] + market_stats["decliners"]) * 100) if (market_stats["advancers"] + market_stats["decliners"]) else 0
        top_gainers = sorted(market_stats["gainers"], key=lambda x: x["change_pct"], reverse=True)[:20]
        top_losers = sorted(market_stats["losers"], key=lambda x: x["change_pct"])[:20]
        top_volume = sorted(market_stats["top_volume"], key=lambda x: x["value"], reverse=True)[:20]

        cur.execute("""
            INSERT INTO market_overview_snapshots
            (snapshot_date, total_stocks, advancers, decliners, unchanged,
             avg_change_pct, market_breadth_pct, overbought_count, oversold_count,
             macd_bullish_count, macd_bearish_count, uptrend_count, downtrend_count,
             top_gainers_json, top_losers_json, top_volume_json, calculated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (TS[:8], len(stocks), market_stats["advancers"], market_stats["decliners"],
              market_stats["unchanged"], round(avg_change, 3), round(breadth, 2),
              market_stats["overbought"], market_stats["oversold"],
              market_stats["macd_bullish"], market_stats["macd_bearish"],
              market_stats["uptrend"], market_stats["downtrend"],
              json.dumps(top_gainers, ensure_ascii=False),
              json.dumps(top_losers, ensure_ascii=False),
              json.dumps(top_volume, ensure_ascii=False),
              datetime.now().isoformat()))
        con.commit()

        P(f"  total: {len(stocks)}")
        P(f"  advancers: {market_stats['advancers']} | decliners: {market_stats['decliners']} | unchanged: {market_stats['unchanged']}")
        P(f"  avg change: {avg_change:.3f}% | breadth: {breadth:.2f}%")
        P(f"  overbought: {market_stats['overbought']} | oversold: {market_stats['oversold']}")
        P(f"  MACD bullish: {market_stats['macd_bullish']} | bearish: {market_stats['macd_bearish']}")
        P(f"  uptrend: {market_stats['uptrend']} | downtrend: {market_stats['downtrend']}")
        P("\n  Top 10 gainers:")
        for g in top_gainers[:10]:
            P(f"    {g['symbol']:<15} +{g['change_pct']:>6.2f}%  close={g['close']}")
        P("\n  Top 10 losers:")
        for g in top_losers[:10]:
            P(f"    {g['symbol']:<15} {g['change_pct']:>+7.2f}%  close={g['close']}")
        P("\n  Top 10 by volume value:")
        for g in top_volume[:10]:
            P(f"    {g['symbol']:<15} value={g['value']/1e9:>6.2f}B  volume={g['volume']/1e6:>7.1f}M")

    P(f"\n【۶】 Report")
    P(f"  TA runs: {total_runs}")
    P(f"  total runs: {cur.execute('SELECT COUNT(*) FROM indicator_calculation_runs').fetchone()[0]}")
    for r in cur.execute("""
        SELECT calculation_key, COUNT(*) FROM indicator_calculation_runs
        WHERE calculation_key LIKE 'TA_%' GROUP BY calculation_key ORDER BY 2 DESC
    """):
        P(f"    {r[1]:>6}  {r[0]}")

    con.close()
    sha = subprocess.run(["sha256sum", MAIN], capture_output=True, text=True).stdout.split()[0]
    P(f"\n  SHA: {sha}")
    (OUT / f"b6_report_{TS}.txt").write_text("\n".join(lines))
    P(f"\n✅ B6-COMPLETE")

if __name__ == "__main__":
    main()
