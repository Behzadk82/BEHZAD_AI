#!/usr/bin/env python3
"""
STAGE 14 (Portfolio) + STAGE 17 (Backtest) + STAGE 18 (Competency) + STAGE 19 (Final Report)
One comprehensive script. Filter quality stocks, load 200-day prices, simulate.
"""
import sqlite3, json, sys, time
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/stage14_19")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)


def sma(arr, n):
    if len(arr) < n: return None
    return float(arr[-n:].mean())


def rsi(arr, n=14):
    if len(arr) < n + 1: return None
    deltas = np.diff(arr[-(n+1):])
    gains = deltas[deltas > 0].sum()
    losses = -deltas[deltas < 0].sum()
    if losses == 0: return 100.0
    rs = gains / losses
    return 100.0 - 100.0 / (1.0 + rs)


def main():
    t0 = time.time()
    P("=" * 60)
    P("STAGE 14+17+18+19 — " + TS)
    P("=" * 60)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    ts_now = datetime.now().isoformat()
    today = datetime.now().strftime("%Y-%m-%d")

    # ═══════════ STAGE 14: PORTFOLIO ═══════════
    P("\n[1] PORTFOLIO — candidate pool from risk_metrics")
    candidates = cur.execute("""
        SELECT symbol, instrument_id, close_price, ann_vol_pct, ann_ret_pct,
               sharpe, sortino, max_drawdown_pct
        FROM risk_metrics_snapshots
        WHERE sortino IS NOT NULL AND sortino > 0
          AND ann_vol_pct BETWEEN 15 AND 55
          AND max_drawdown_pct > -40
          AND n_days >= 150
          AND close_price > 100
    """).fetchall()
    P("  quality candidates: " + str(len(candidates)))

    if not candidates:
        P("  FATAL: no candidates")
        con.close()
        return 1

    # Sector assignment for diversification
    sec_map = {}
    for r in cur.execute("SELECT symbol, sector_name FROM instruments WHERE sector_name IS NOT NULL"):
        sec_map[r["symbol"]] = r["sector_name"]

    # Sector diversity helper — max 3 per sector
    def select_diverse(rows, n=30, max_per_sector=3):
        seen = defaultdict(int)
        out = []
        for r in rows:
            sec = sec_map.get(r["symbol"], "OTHER")
            if seen[sec] >= max_per_sector: continue
            seen[sec] += 1
            out.append(r)
            if len(out) >= n: break
        return out

    # 5 portfolio strategies
    portfolios = {}

    # 1. Equal weight — top 30 Sortino (diverse)
    by_sortino = sorted(candidates, key=lambda x: -x["sortino"])
    portfolios["equal_weight"] = select_diverse(by_sortino, 30)

    # 2. Risk parity — top 30 Sortino, inverse vol weights
    portfolios["risk_parity"] = select_diverse(by_sortino, 30)

    # 3. Max Sharpe — top 30 Sharpe
    by_sharpe = sorted(candidates, key=lambda x: -x["sharpe"])
    portfolios["max_sharpe"] = select_diverse(by_sharpe, 30)

    # 4. Min volatility — bottom 30 vol (but still >15%)
    by_vol = sorted(candidates, key=lambda x: x["ann_vol_pct"])
    portfolios["min_vol"] = select_diverse(by_vol, 30)

    # 5. Momentum — top 30 by ret_20d from valuation
    val_momo = cur.execute("""
        SELECT v.symbol, v.instrument_id, v.close_price, v.ret_20d,
               r.ann_vol_pct, r.sharpe, r.sortino, r.max_drawdown_pct
        FROM valuation_snapshots_v2 v
        INNER JOIN risk_metrics_snapshots r ON v.symbol = r.symbol
        WHERE v.ret_20d IS NOT NULL AND v.ret_20d > 5
          AND r.ann_vol_pct BETWEEN 15 AND 55
          AND r.max_drawdown_pct > -40
          AND r.n_days >= 150
        ORDER BY v.ret_20d DESC
    """).fetchall()
    portfolios["momentum"] = select_diverse(val_momo, 30) if len(val_momo) >= 10 else []

    for pname, holdings in portfolios.items():
        P("  " + pname.ljust(15) + " -> " + str(len(holdings)) + " stocks")

    # Load 100-day history for all unique portfolio stocks
    all_ids = set()
    for holdings in portfolios.values():
        for h in holdings:
            all_ids.add(h["instrument_id"])
    all_ids = list(all_ids)
    P("\n  loading 100-day history for " + str(len(all_ids)) + " unique stocks")

    hist = defaultdict(list)
    for bi in range(0, len(all_ids), 50):
        chunk = all_ids[bi:bi+50]
        iph = ",".join(["?"] * len(chunk))
        for r in cur.execute("""
            SELECT instrument_id, source_date_raw as d, close_price
            FROM market_history_records
            WHERE instrument_id IN (""" + iph + """) AND volume > 0
              AND source_date_raw >= (
                SELECT source_date_raw FROM market_history_records h2
                WHERE h2.instrument_id = market_history_records.instrument_id AND h2.volume > 0
                ORDER BY h2.source_date_raw DESC LIMIT 1 OFFSET 99
              )
            ORDER BY instrument_id, source_date_raw
        """, chunk):
            hist[r["instrument_id"]].append((str(r["d"]), float(r["close_price"] or 0)))
    P("  loaded: " + str(len(hist)) + " stocks (" + str(int(time.time()-t0)) + "s)")

    # Create tables
    cur.execute("""CREATE TABLE IF NOT EXISTS portfolio_optimization_results (
        po_id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_date TEXT, strategy_name TEXT,
        n_holdings INTEGER, ann_return_pct REAL, ann_vol_pct REAL,
        sharpe REAL, max_drawdown_pct REAL, avg_correlation REAL,
        total_weight REAL, notes TEXT, calculated_at TEXT)""")
    cur.execute("DELETE FROM portfolio_optimization_results")

    cur.execute("""CREATE TABLE IF NOT EXISTS portfolio_holdings (
        hold_id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_date TEXT, strategy_name TEXT, symbol TEXT, instrument_id TEXT,
        weight REAL, sortino REAL, sharpe REAL, ann_vol_pct REAL,
        ret_20d REAL, close_price REAL, calculated_at TEXT)""")
    cur.execute("DELETE FROM portfolio_holdings")
    con.commit()

    # Compute each portfolio
    port_results = []
    port_holdings_rows = []

    for pname, holdings in portfolios.items():
        if len(holdings) < 5: 
            P("  " + pname + ": skip (<5 stocks)")
            continue

        # Get price returns per stock
        rets_by_iid = {}
        for h in holdings:
            iid = h["instrument_id"]
            prices = hist.get(iid, [])
            if len(prices) < 20: continue
            rets = {}
            for i in range(1, len(prices)):
                d = prices[i][0]; c = prices[i][1]; pc = prices[i-1][1]
                if pc > 0 and abs((c-pc)/pc) < 0.5:
                    rets[d] = (c - pc) / pc
            if len(rets) >= 20:
                rets_by_iid[iid] = rets

        if len(rets_by_iid) < 5:
            P("  " + pname + ": skip (not enough price data)")
            continue

        # Common dates
        all_dates_sets = [set(r.keys()) for r in rets_by_iid.values()]
        common_dates = sorted(set.intersection(*all_dates_sets)) if all_dates_sets else []
        if len(common_dates) < 20:
            P("  " + pname + ": skip (<20 common dates)")
            continue

        # Weights
        if pname == "risk_parity":
            # inverse vol
            inv_vols = {}
            for h in holdings:
                iid = h["instrument_id"]
                if iid in rets_by_iid:
                    inv_vols[iid] = 1.0 / max(h["ann_vol_pct"], 1)
            total = sum(inv_vols.values())
            weights = {iid: w / total for iid, w in inv_vols.items()}
        else:
            n_act = len(rets_by_iid)
            weights = {iid: 1.0 / n_act for iid in rets_by_iid}

        # Portfolio daily returns
        port_rets = []
        for d in common_dates:
            r_day = sum(weights[iid] * rets_by_iid[iid].get(d, 0) for iid in weights if d in rets_by_iid[iid])
            port_rets.append(r_day)
        pr = np.array(port_rets)
        if len(pr) < 10: continue

        ann_ret = float(pr.mean()) * 252 * 100
        ann_vol = float(pr.std()) * np.sqrt(252) * 100
        sharpe = (ann_ret / ann_vol) if ann_vol > 0 else 0

        # Max drawdown on cumulative
        cum = np.cumprod(1 + pr)
        peak = np.maximum.accumulate(cum)
        dd = (cum - peak) / peak
        mdd = float(dd.min()) * 100 if len(dd) > 0 else 0

        # Avg correlation (sample pairs)
        iids_act = list(weights.keys())
        corrs = []
        for i in range(0, min(len(iids_act), 10)):
            for j in range(i + 1, min(len(iids_act), 10)):
                ri = [rets_by_iid[iids_act[i]].get(d, 0) for d in common_dates]
                rj = [rets_by_iid[iids_act[j]].get(d, 0) for d in common_dates]
                if len(ri) >= 10 and np.std(ri) > 0 and np.std(rj) > 0:
                    c = float(np.corrcoef(ri, rj)[0, 1])
                    if np.isfinite(c):
                        corrs.append(c)
        avg_corr = float(np.mean(corrs)) if corrs else 0

        port_results.append({
            "name": pname, "n": len(weights), "ann_ret": ann_ret,
            "ann_vol": ann_vol, "sharpe": sharpe, "mdd": mdd,
            "avg_corr": avg_corr, "notes": "equal-weight" if pname != "risk_parity" else "inverse-vol",
        })

        # Store holdings
        for h in holdings:
            iid = h["instrument_id"]
            if iid not in weights: continue
            r20_row = cur.execute("SELECT ret_20d FROM valuation_snapshots_v2 WHERE symbol=?", (h["symbol"],)).fetchone()
            r20 = float(r20_row["ret_20d"] or 0) if r20_row else 0
            port_holdings_rows.append((
                today, pname, h["symbol"], iid,
                round(weights[iid], 4),
                round(h["sortino"] or 0, 2),
                round(h["sharpe"] or 0, 2),
                round(h["ann_vol_pct"] or 0, 2),
                round(r20, 2),
                round(h["close_price"] or 0, 2),
                ts_now
            ))

        P("  " + pname.ljust(15) + " n=" + str(len(weights)).rjust(3) +
          "  ret=" + format(ann_ret, "+.1f") + "%  vol=" + format(ann_vol, ".1f") + "%" +
          "  sharpe=" + format(sharpe, ".2f") + "  mdd=" + format(mdd, ".1f") + "%" +
          "  corr=" + format(avg_corr, ".2f"))

    if port_results:
        for r in port_results:
            cur.execute("""INSERT INTO portfolio_optimization_results
                (snapshot_date, strategy_name, n_holdings, ann_return_pct, ann_vol_pct,
                 sharpe, max_drawdown_pct, avg_correlation, total_weight, notes, calculated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (today, r["name"], r["n"], round(r["ann_ret"], 2), round(r["ann_vol"], 2),
                 round(r["sharpe"], 2), round(r["mdd"], 2), round(r["avg_corr"], 3),
                 1.0, r["notes"], ts_now))
        cur.executemany("""INSERT INTO portfolio_holdings
            (snapshot_date, strategy_name, symbol, instrument_id, weight,
             sortino, sharpe, ann_vol_pct, ret_20d, close_price, calculated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""", port_holdings_rows)
        con.commit()
        P("\n  stored portfolios: " + str(len(port_results)) + "  holdings: " + str(len(port_holdings_rows)))

    # ═══════════ STAGE 17: BACKTEST ═══════════
    P("\n[2] BACKTEST — top 50 stocks by market cap")
    bt_universe = cur.execute("""
        SELECT symbol, instrument_id FROM valuation_snapshots_v2
        WHERE market_cap IS NOT NULL AND market_cap > 0 AND close_price > 100
        ORDER BY market_cap DESC LIMIT 50
    """).fetchall()
    P("  universe: " + str(len(bt_universe)))

    bt_ids = [b["instrument_id"] for b in bt_universe]
    bt_hist = defaultdict(list)
    for bi in range(0, len(bt_ids), 25):
        chunk = bt_ids[bi:bi+25]
        iph = ",".join(["?"] * len(chunk))
        for r in cur.execute("""
            SELECT instrument_id, source_date_raw as d, close_price
            FROM market_history_records
            WHERE instrument_id IN (""" + iph + """) AND volume > 0
              AND source_date_raw >= (
                SELECT source_date_raw FROM market_history_records h2
                WHERE h2.instrument_id = market_history_records.instrument_id AND h2.volume > 0
                ORDER BY h2.source_date_raw DESC LIMIT 1 OFFSET 199
              )
            ORDER BY instrument_id, source_date_raw
        """, chunk):
            bt_hist[r["instrument_id"]].append((str(r["d"]), float(r["close_price"] or 0)))
    P("  loaded: " + str(len(bt_hist)) + " stocks (" + str(int(time.time()-t0)) + "s)")

    cur.execute("""CREATE TABLE IF NOT EXISTS backtest_results_final (
        bt_id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_date TEXT, symbol TEXT, instrument_id TEXT, strategy TEXT,
        n_trades INTEGER, total_return_pct REAL, max_dd_pct REAL,
        sharpe REAL, win_rate_pct REAL, benchmark_ret_pct REAL,
        vs_benchmark_pct REAL, calculated_at TEXT)""")
    cur.execute("DELETE FROM backtest_results_final")
    con.commit()

    def simulate_strategy(prices, strategy, fee=0.004):
        if len(prices) < 30: return None
        closes = np.array([p[1] for p in prices])
        if closes[0] <= 0: return None

        capital = 1000.0
        shares = 0.0
        trades = 0
        wins = 0
        in_pos = False
        entry_price = 0.0
        benchmark_start = closes[0]
        equity = [1000.0]

        for i in range(20, len(closes)):
            c = closes[i]
            if c <= 0: continue
            window = closes[:i+1]

            buy = False
            sell = False

            if strategy == "buy_hold":
                if i == 20 and not in_pos:
                    buy = True
            elif strategy == "sma_20_50":
                if i >= 51:
                    s20 = window[-20:].mean()
                    s50 = window[-50:].mean()
                    s20_prev = window[-21:-1].mean()
                    s50_prev = window[-51:-1].mean()
                    if s20 > s50 and s20_prev <= s50_prev: buy = True
                    elif s20 < s50 and s20_prev >= s50_prev: sell = True
            elif strategy == "rsi_14":
                if i >= 16:
                    r = rsi(window, 14)
                    r_prev = rsi(window[:-1], 14)
                    if r is not None and r < 30 and (r_prev is None or r_prev >= 30): buy = True
                    elif r is not None and r > 70 and (r_prev is None or r_prev <= 70): sell = True
            elif strategy == "momentum_20d":
                if i >= 21:
                    ret20 = (c - window[-21]) / window[-21] if window[-21] > 0 else 0
                    if ret20 > 0.10 and not in_pos: buy = True
                    elif ret20 < -0.05 and in_pos: sell = True
            elif strategy == "mean_reversion":
                if i >= 6:
                    ret5 = (c - window[-6]) / window[-6] if window[-6] > 0 else 0
                    if ret5 < -0.10 and not in_pos: buy = True
                    elif ret5 > 0.05 and in_pos: sell = True

            if buy and not in_pos:
                shares = capital / (c * (1 + fee))
                entry_price = c
                capital = 0
                trades += 1
                in_pos = True
            elif sell and in_pos:
                proceeds = shares * c * (1 - fee)
                if c > entry_price: wins += 1
                capital = proceeds
                shares = 0
                in_pos = False

            equity.append(capital + shares * c)

        if in_pos:
            c = closes[-1]
            proceeds = shares * c * (1 - fee)
            if c > entry_price: wins += 1
            capital = proceeds

        final = capital if not in_pos else capital + shares * closes[-1]
        ret_pct = (final - 1000.0) / 1000.0 * 100
        benchmark_ret = (closes[-1] - benchmark_start) / benchmark_start * 100 if benchmark_start > 0 else 0

        # Sharpe from equity
        eq = np.array(equity)
        if len(eq) > 5:
            er = np.diff(eq) / np.maximum(eq[:-1], 1e-9)
            er = er[np.isfinite(er) & (np.abs(er) < 0.5)]
            if len(er) > 3 and er.std() > 0:
                sharpe = (er.mean() / er.std()) * np.sqrt(252)
            else:
                sharpe = 0
        else:
            sharpe = 0

        # Max DD
        peak = np.maximum.accumulate(eq)
        dd = (eq - peak) / peak
        mdd = float(dd.min()) * 100 if len(dd) > 0 else 0

        wr = (wins / trades * 100) if trades > 0 else 0

        return {
            "trades": trades, "total_return": ret_pct, "mdd": mdd,
            "sharpe": sharpe, "win_rate": wr, "benchmark": benchmark_ret,
            "vs_bench": ret_pct - benchmark_ret
        }

    strategies = ["buy_hold", "sma_20_50", "rsi_14", "momentum_20d", "mean_reversion"]
    sym_map_bt = {b["instrument_id"]: b["symbol"] for b in bt_universe}

    bt_rows = []
    for iid, prices in bt_hist.items():
        sym = sym_map_bt.get(iid, "")
        for strat in strategies:
            res = simulate_strategy(prices, strat)
            if res:
                bt_rows.append((today, sym, iid, strat, res["trades"],
                               round(res["total_return"], 2), round(res["mdd"], 2),
                               round(res["sharpe"], 3), round(res["win_rate"], 2),
                               round(res["benchmark"], 2), round(res["vs_bench"], 2),
                               ts_now))

    P("  total backtest rows: " + str(len(bt_rows)))
    if bt_rows:
        cur.executemany("""INSERT INTO backtest_results_final
            (run_date, symbol, instrument_id, strategy, n_trades, total_return_pct,
             max_dd_pct, sharpe, win_rate_pct, benchmark_ret_pct, vs_benchmark_pct, calculated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", bt_rows)
        con.commit()

    # ═══════════ STAGE 18: COMPETENCY ═══════════
    P("\n[3] COMPETENCY MATRIX")
    cur.execute("""CREATE TABLE IF NOT EXISTS analyst_competency_framework (
        skill_id INTEGER PRIMARY KEY AUTOINCREMENT,
        skill_name TEXT, category TEXT, status TEXT, notes TEXT, updated_at TEXT)""")
    cur.execute("DELETE FROM analyst_competency_framework")

    skills = [
        ("data_collection", "data", "available", "TSETMC + codal"),
        ("data_quality_check", "data", "available", "Stage 10/12"),
        ("technical_analysis", "analysis", "partial", "8 indicators, no Elliott/Wyckoff"),
        ("fundamental_analysis", "analysis", "missing", "D10 blocked"),
        ("valuation", "analysis", "partial", "market cap + 52w, no DCF"),
        ("macro_analysis", "analysis", "partial", "USD/EUR only"),
        ("quantitative_modeling", "analysis", "missing", "no ARIMA/GARCH"),
        ("machine_learning", "ml", "partial", "Logistic AUC 0.564"),
        ("sentiment_analysis", "ml", "partial", "lexicon only"),
        ("microstructure_analysis", "analysis", "partial", "clienttype + VWAP, no DOM"),
        ("industry_analysis", "analysis", "available", "54 industries, peer comparison"),
        ("event_analysis", "analysis", "available", "1360 events classified"),
        ("risk_management", "risk", "available", "VaR/CVaR/Sharpe/Sortino/Beta"),
        ("portfolio_management", "risk", "available", "5 strategies"),
        ("derivatives_analysis", "analysis", "partial", "2052 contracts, no Greeks"),
        ("behavioral_finance", "analysis", "partial", "panic/euphoria/divergence"),
        ("backtesting", "validation", "available", "5 strategies × 50 stocks"),
        ("reporting", "delivery", "available", "JSON + dashboard"),
        ("nlp_persian", "ml", "partial", "lexicon only, no transformer"),
        ("llm_integration", "ml", "missing", "no LLM connected"),
    ]

    for sk in skills:
        cur.execute("""INSERT INTO analyst_competency_framework
            (skill_name, category, status, notes, updated_at)
            VALUES (?,?,?,?,?)""", (sk[0], sk[1], sk[2], sk[3], ts_now))
    con.commit()

    stat_counts = defaultdict(int)
    for sk in skills:
        stat_counts[sk[2]] += 1
    P("  skills: " + str(len(skills)) + "  " + str(dict(stat_counts)))

    # ═══════════ STAGE 19: FINAL REPORT ═══════════
    P("\n[4] FINAL REPORT — aggregate all stages")

    jdir = OUT / "dashboards"
    jdir.mkdir(exist_ok=True)

    def dump(sql, fn):
        rows = [dict(r) for r in cur.execute(sql).fetchall()]
        (jdir / fn).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
        return len(rows)

    n1 = dump("SELECT * FROM portfolio_optimization_results ORDER BY sharpe DESC", "01_portfolios.json")
    n2 = dump("SELECT * FROM portfolio_holdings ORDER BY strategy_name, weight DESC", "02_portfolio_holdings.json")
    n3 = dump("""SELECT strategy, COUNT(*) as n, ROUND(AVG(total_return_pct), 2) as avg_ret,
                        ROUND(AVG(sharpe), 2) as avg_sharpe, ROUND(AVG(win_rate_pct), 1) as avg_wr,
                        ROUND(AVG(vs_benchmark_pct), 2) as avg_vs_bench
                 FROM backtest_results_final GROUP BY strategy ORDER BY avg_ret DESC""",
              "03_backtest_summary.json")
    n4 = dump("""SELECT symbol, strategy, total_return_pct, sharpe, win_rate_pct, vs_benchmark_pct
                 FROM backtest_results_final ORDER BY total_return_pct DESC LIMIT 100""",
              "04_backtest_top.json")
    n5 = dump("SELECT * FROM analyst_competency_framework", "05_competency.json")

    P("  JSON: " + str(n1) + " port, " + str(n2) + " holdings, " + str(n3) + " bt_sum, " + str(n4) + " bt_top, " + str(n5) + " comp")

    # Final summary
    P("\n" + "=" * 60)
    P("FINAL SUMMARY — STAGES 14+17+18+19")
    P("=" * 60)
    P("  Portfolios:         " + str(len(port_results)))
    P("  Portfolio holdings: " + str(len(port_holdings_rows)))
    P("  Backtest rows:      " + str(len(bt_rows)))
    P("  Competency skills:  " + str(len(skills)))

    if port_results:
        P("\n  Best portfolios (by Sharpe):")
        for r in sorted(port_results, key=lambda x: -x["sharpe"])[:3]:
            P("    " + r["name"].ljust(15) + "  ret=" + format(r["ann_ret"], "+.1f") + "%  vol=" +
              format(r["ann_vol"], ".1f") + "%  sharpe=" + format(r["sharpe"], ".2f") + "  n=" + str(r["n"]))

    if bt_rows:
        P("\n  Backtest by strategy (avg):")
        for r in cur.execute("""
            SELECT strategy, COUNT(*) as n, ROUND(AVG(total_return_pct), 2) as ret,
                   ROUND(AVG(sharpe), 2) as sh, ROUND(AVG(win_rate_pct), 1) as wr,
                   ROUND(AVG(vs_benchmark_pct), 2) as vs
            FROM backtest_results_final GROUP BY strategy ORDER BY ret DESC
        """):
            P("    " + str(r["strategy"]).ljust(18) + " n=" + str(r["n"]).rjust(3) +
              "  ret=" + format(r["ret"], "+.1f") + "%  sharpe=" + format(r["sh"], ".2f") +
              "  wr=" + format(r["wr"], ".1f") + "%  vs_bench=" + format(r["vs"], "+.1f") + "%")

    P("  elapsed: " + str(int(time.time() - t0)) + "s")
    con.close()
    P("\n✅ STAGES 14+17+18+19 COMPLETE")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
