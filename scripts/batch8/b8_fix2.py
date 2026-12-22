#!/usr/bin/env python3
"""B8-FIX2: full coverage + adjusted change + filter garbage from screeners"""
import sqlite3, sys, subprocess, json, hashlib, os, time
import numpy as np
from collections import defaultdict
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)

def main():
    t0 = time.time()
    P(f"═══ B8-FIX2 — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b8_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b8_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=OFF")
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("PRAGMA cache_size=-100000")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    P("\n【۱】 Load indicators")
    ind_data = defaultdict(dict)
    keys = ('SMA_20_1d','SMA_50_1d','SMA_100_1d','RSI_14_1d','MACD_line_12_26_9_1d','MACD_signal_12_26_9_1d','ATR_14_1d')
    ph = ','.join(['?']*len(keys))
    for row in cur.execute(f"SELECT symbol, calculation_key, result_json FROM indicator_calculation_runs WHERE calculation_key IN ({ph})", keys):
        try:
            ind_data[row["symbol"]][row["calculation_key"]] = {str(x["date"]): x["value"] for x in json.loads(row["result_json"])}
        except: pass
    P(f"  symbols: {len(ind_data)}")

    P("\n【۲】 Stocks (all with ≥30 days)")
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

    P("\n【۳】 Load all history (batched)")
    hist_by_inst = defaultdict(list)
    BATCH = 100
    for bi in range(0, len(stock_ids), BATCH):
        chunk = stock_ids[bi:bi+BATCH]
        iph = ','.join(['?']*len(chunk))
        for row in cur.execute(f"""
            SELECT instrument_id, source_date_raw as d, high_price, low_price, close_price, volume, previous_close
            FROM market_history_records
            WHERE instrument_id IN ({iph}) AND volume > 0
            ORDER BY instrument_id, source_date_raw
        """, chunk):
            hist_by_inst[row["instrument_id"]].append((
                str(row["d"]), float(row["high_price"] or 0), float(row["low_price"] or 0),
                float(row["close_price"] or 0), float(row["volume"] or 0), float(row["previous_close"] or 0)))
        if (bi // BATCH + 1) % 3 == 0:
            P(f"    {min(bi+BATCH, len(stock_ids))}/{len(stock_ids)} ({time.time()-t0:.0f}s)")
    P(f"  loaded: {len(hist_by_inst)}")

    P("\n【۴】 Clear + rebuild")
    for t in ["market_overview_snapshots","market_rankings","stock_screeners"]:
        cur.execute(f"DELETE FROM {t}")
    cur.execute("DELETE FROM indicator_calculation_runs WHERE calculation_key LIKE 'TA_%'")
    con.commit()

    INSERT_TA = "INSERT INTO indicator_calculation_runs (instrument_id,symbol,reference_id,calculation_key,parameters_json,input_hash,result_json,calculated_at,quality_status) VALUES (?,?,?,?,?,?,?,?,'complete')"
    batch = []
    total_ta = 0

    ms = {"adv":0,"dec":0,"unc":0,"ob":0,"os":0,"mb":0,"mr":0,"ut":0,"dt":0,
          "changes":[],"gainers":[],"losers":[],"vol":[],
          "screeners":defaultdict(list),
          "skip_placeholder":0, "skip_rsi_edge":0, "skip_adjust":0}

    for iid, hist in hist_by_inst.items():
        sym = sym_map.get(iid, "")
        if len(hist) < 30: continue

        # Skip placeholder stocks (close <= 10 rial is suspicious)
        if hist[-1][3] <= 10.0:
            ms["skip_placeholder"] += 1
            continue

        hist_200 = hist[-200:] if len(hist) > 200 else hist
        dates = [h[0] for h in hist_200]
        highs = np.array([h[1] for h in hist_200], dtype=float)
        lows  = np.array([h[2] for h in hist_200], dtype=float)
        closes= np.array([h[3] for h in hist_200], dtype=float)
        vols  = np.array([h[4] for h in hist_200], dtype=float)
        prevs = np.array([h[5] for h in hist_200], dtype=float)

        ind = ind_data.get(sym, {})
        sma20 = ind.get("SMA_20_1d", {}); sma50 = ind.get("SMA_50_1d", {}); sma100 = ind.get("SMA_100_1d", {})
        rsi14 = ind.get("RSI_14_1d", {}); macd_l = ind.get("MACD_line_12_26_9_1d", {}); macd_s = ind.get("MACD_signal_12_26_9_1d", {})
        atr14 = ind.get("ATR_14_1d", {})

        # SR + trend + states
        sr20 = [{"date": dates[i], "support": round(float(lows[i-19:i+1].min()),4), "resistance": round(float(highs[i-19:i+1].max()),4)} for i in range(19, len(closes))]
        sr50 = [{"date": dates[i], "support": round(float(lows[i-49:i+1].min()),4), "resistance": round(float(highs[i-49:i+1].max()),4)} for i in range(49, len(closes))]
        trend = []
        for d in dates:
            v20 = sma20.get(d); v50 = sma50.get(d); v100 = sma100.get(d)
            if v20 is None or v50 is None: continue
            if v100 is None:
                t = "uptrend" if v20 > v50 else "downtrend" if v20 < v50 else "sideways"
            else:
                t = "uptrend" if v20 > v50 > v100 else "downtrend" if v20 < v50 < v100 else "sideways"
            trend.append({"date": d, "value": t})
        rsi_st = [{"date": d, "value": "overbought" if v>=70 else "oversold" if v<=30 else "neutral"} for d,v in sorted(rsi14.items())]
        macd_st = [{"date": d, "value": "bullish" if macd_l[d]>macd_s[d] else "bearish" if macd_l[d]<macd_s[d] else "neutral"} for d in sorted(macd_l.keys()) if d in macd_s]
        brk = [{"date": dates[i], "breakout": 1 if closes[i]>highs[i-20:i].max() else 0, "breakdown": 1 if closes[i]<lows[i-20:i].min() else 0} for i in range(20, len(closes))]
        cmap = dict(zip(dates, closes))
        vp = [{"date": d, "value": round(100*atr14[d]/cmap[d],4)} for d in sorted(atr14.keys()) if d in cmap and cmap[d]>0]

        chash = hashlib.sha256(",".join(f"{x:.4f}" for x in closes).encode()).hexdigest()
        ts_now = datetime.now().isoformat(timespec="microseconds")
        for key, data in [("TA_SR_20_1d",sr20),("TA_SR_50_1d",sr50),("TA_TREND_1d",trend),("TA_RSI_STATE_1d",rsi_st),("TA_MACD_STATE_1d",macd_st),("TA_BREAKOUT_20_1d",brk),("TA_VOL_PCT_1d",vp)]:
            if data:
                batch.append((iid, sym, f"{iid}:{key}", key, '{"params":"default"}', chash, json.dumps(data, ensure_ascii=False), ts_now))
                total_ta += 1
        if len(batch) >= 2000:
            cur.executemany(INSERT_TA, batch); con.commit(); batch = []

        # === ADJUSTED CHANGE ===
        chg = 0
        if len(closes) >= 2 and closes[-2] > 0:
            raw_chg = (closes[-1] - closes[-2]) / closes[-2] * 100
            if prevs[-1] > 0:
                chg_adj = (closes[-1] - prevs[-1]) / prevs[-1] * 100
                chg = chg_adj if abs(raw_chg - chg_adj) > 20 else raw_chg
            else:
                chg = raw_chg
            if abs(chg) > 25:
                ms["skip_adjust"] += 1
                chg = 0

        ms["changes"].append(chg)
        if chg > 0.5: ms["adv"] += 1
        elif chg < -0.5: ms["dec"] += 1
        else: ms["unc"] += 1

        last_rsi = rsi_st[-1]["value"] if rsi_st else "neutral"
        last_macd = macd_st[-1]["value"] if macd_st else "neutral"
        last_trend = trend[-1]["value"] if trend else "sideways"
        last_brk = brk[-1]["breakout"] if brk else 0
        last_rsi_num = rsi14.get(dates[-1]) if dates else None

        # RSI edge filter: skip if 0 or 100 (flat/equal closes)
        rsi_valid = last_rsi_num is not None and 0.5 < last_rsi_num < 99.5
        if not rsi_valid and last_rsi in ("overbought", "oversold"):
            ms["skip_rsi_edge"] += 1

        if last_rsi == "overbought": ms["ob"] += 1
        if last_rsi == "oversold": ms["os"] += 1
        if last_macd == "bullish": ms["mb"] += 1
        if last_macd == "bearish": ms["mr"] += 1
        if last_trend == "uptrend": ms["ut"] += 1
        if last_trend == "downtrend": ms["dt"] += 1

        if abs(chg) <= 25:
            ms["gainers"].append({"symbol": sym, "instrument_id": iid, "chg": round(chg,3), "close": float(closes[-1])})
            ms["losers"].append({"symbol": sym, "instrument_id": iid, "chg": round(chg,3), "close": float(closes[-1])})
        ms["vol"].append({"symbol": sym, "instrument_id": iid, "value": float(vols[-1]*closes[-1]), "volume": float(vols[-1]), "close": float(closes[-1])})

        base_info = {"symbol": sym, "instrument_id": iid, "close": float(closes[-1]), "chg": round(chg,3), "rsi": last_rsi_num, "trend": last_trend, "macd": last_macd, "brk": last_brk}

        # Only add to screeners if RSI is valid (not edge 0/100)
        if rsi_valid:
            if last_rsi == "oversold": ms["screeners"]["oversold"].append(base_info)
            if last_rsi == "overbought": ms["screeners"]["overbought"].append(base_info)
        if last_macd == "bullish" and last_trend == "uptrend": ms["screeners"]["bullish_trend"].append(base_info)
        if last_brk == 1: ms["screeners"]["breakout"].append(base_info)
        if last_trend == "uptrend" and rsi_valid and last_rsi != "overbought": ms["screeners"]["uptrend_room"].append(base_info)

    if batch: cur.executemany(INSERT_TA, batch); con.commit()

    P(f"\n  TA runs: {total_ta}")
    P(f"  skip placeholder (close≤10): {ms['skip_placeholder']}")
    P(f"  skip RSI edge (0/100): {ms['skip_rsi_edge']}")
    P(f"  skip adjustment (>25%): {ms['skip_adjust']}")

    P("\n【۵】 Snapshot + rankings + screeners")
    if ms["changes"]:
        avg = sum(ms["changes"]) / len(ms["changes"])
        ta = ms["adv"] + ms["dec"]
        bd = (ms["adv"] / ta * 100) if ta else 0
        sd = TS[:8]
        tg = sorted(ms["gainers"], key=lambda x: x["chg"], reverse=True)[:20]
        tl = sorted(ms["losers"], key=lambda x: x["chg"])[:20]
        tv = sorted(ms["vol"], key=lambda x: x["value"], reverse=True)[:20]
        ts_now = datetime.now().isoformat()

        cur.execute("""INSERT INTO market_overview_snapshots (snapshot_date,total_stocks,advancers,decliners,unchanged,avg_change_pct,market_breadth_pct,overbought_count,oversold_count,macd_bullish_count,macd_bearish_count,uptrend_count,downtrend_count,top_gainers_json,top_losers_json,top_volume_json,calculated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (sd, len(ms["changes"]), ms["adv"], ms["dec"], ms["unc"], round(avg,3), round(bd,2),
                     ms["ob"], ms["os"], ms["mb"], ms["mr"], ms["ut"], ms["dt"],
                     json.dumps(tg,ensure_ascii=False), json.dumps(tl,ensure_ascii=False), json.dumps(tv,ensure_ascii=False), ts_now))
        P(f"  total={len(ms['changes'])} adv={ms['adv']} dec={ms['dec']} unc={ms['unc']} avg={avg:.2f}% breadth={bd:.1f}%")

        INS_R = "INSERT INTO market_rankings (snapshot_date,ranking_type,rank,symbol,instrument_id,value,close_price,change_pct,calculated_at) VALUES (?,?,?,?,?,?,?,?,?)"
        rankings = []
        for i, g in enumerate(sorted(ms["gainers"], key=lambda x: x["chg"], reverse=True)[:20], 1):
            rankings.append((sd, "top_gainers", i, g["symbol"], g["instrument_id"], g["chg"], g["close"], g["chg"], ts_now))
        for i, g in enumerate(sorted(ms["losers"], key=lambda x: x["chg"])[:20], 1):
            rankings.append((sd, "top_losers", i, g["symbol"], g["instrument_id"], g["chg"], g["close"], g["chg"], ts_now))
        for i, g in enumerate(sorted(ms["vol"], key=lambda x: x["value"], reverse=True)[:20], 1):
            rankings.append((sd, "top_value", i, g["symbol"], g["instrument_id"], g["value"], g["close"], 0, ts_now))
        cur.executemany(INS_R, rankings)

        INS_S = "INSERT INTO stock_screeners (snapshot_date,screener_type,symbol,instrument_id,close_price,change_pct,rsi,trend,macd_state,breakout,calculated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)"
        screeners = []
        for typ, items in ms["screeners"].items():
            for x in items:
                screeners.append((sd, typ, x["symbol"], x["instrument_id"], x["close"], x["chg"], x["rsi"], x["trend"], x["macd"], x["brk"], ts_now))
        cur.executemany(INS_S, screeners)
        con.commit()
        P(f"  rankings: {len(rankings)}, screeners: {len(screeners)}")
        for typ in sorted(ms["screeners"].keys()):
            P(f"    {typ:<20} {len(ms['screeners'][typ]):>6}")

    P(f"\n  elapsed: {time.time()-t0:.0f}s")
    con.close()
    P("\n✅ B8-FIX2 complete")
    P("\n═══ VERIFY ═══")
    con2 = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    c = con2.cursor()
    P(f"  total_stocks: {c.execute('SELECT total_stocks FROM market_overview_snapshots').fetchone()[0]}")
    P(f"  advancers: {c.execute('SELECT advancers FROM market_overview_snapshots').fetchone()[0]}")
    n_os = c.execute("SELECT COUNT(*) FROM stock_screeners WHERE screener_type='oversold'").fetchone()[0]
    P(f"  oversold screeners: {n_os}")
    rsi_min = c.execute("SELECT MIN(rsi) FROM stock_screeners WHERE screener_type='oversold'").fetchone()[0]
    P(f"  min RSI in oversold: {rsi_min}")
    con2.close()

if __name__ == "__main__":
    main()
