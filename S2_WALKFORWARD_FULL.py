#!/usr/bin/env python3
"""Stage 17 FULL — walk-forward on ALL stocks (not just 20)"""
import sqlite3, sys, time
import numpy as np
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)

def sma(x, n):
    if len(x) < n: return np.full(len(x), np.nan)
    o = np.full(len(x), np.nan); cs = np.cumsum(x)
    o[n-1:] = (cs[n-1:] - np.concatenate([[0], cs[:-n]])) / n
    return o

def rsi(c, n=14):
    if len(c) < n+1: return np.full(len(c), np.nan)
    d = np.diff(c); g = np.where(d>0,d,0.0); l = np.where(d<0,-d,0.0)
    ag = np.convolve(g, np.ones(n)/n, 'valid')
    al = np.convolve(l, np.ones(n)/n, 'valid')
    rs = ag/(al+1e-12); o = np.full(len(c), np.nan)
    o[n:] = 100 - 100/(1+rs); return o

def simulate(closes, buy_sig, sell_sig, fee=0.005):
    cap = 1000.0; pos = 0.0; trades = 0; wins = 0; cost = 0.0
    for i in range(1, len(closes)):
        c = closes[i]
        if c <= 0: continue
        if buy_sig[i] and pos == 0:
            pos = cap / (c * (1 + fee)); cost = cap; cap = 0; trades += 1
        elif sell_sig[i] and pos > 0:
            proc = pos * c * (1 - fee)
            if proc > cost: wins += 1
            cap = proc; pos = 0
    if pos > 0:
        cap = pos * closes[-1] * (1 - fee)
    return (cap - 1000) / 1000 * 100, trades, wins

def signals_sma(closes, f=20, s=50):
    if len(closes) < s + 2:
        return np.zeros(len(closes), bool), np.zeros(len(closes), bool)
    sf = sma(closes, f); ss = sma(closes, s)
    buy = np.zeros(len(closes), bool); sell = np.zeros(len(closes), bool)
    for i in range(s+1, len(closes)):
        if np.isfinite(sf[i]) and np.isfinite(ss[i]) and np.isfinite(sf[i-1]) and np.isfinite(ss[i-1]):
            if sf[i] > ss[i] and sf[i-1] <= ss[i-1]: buy[i] = True
            elif sf[i] < ss[i] and sf[i-1] >= ss[i-1]: sell[i] = True
    return buy, sell

def signals_rsi(closes):
    r = rsi(closes, 14)
    buy = np.zeros(len(closes), bool); sell = np.zeros(len(closes), bool)
    for i in range(1, len(closes)):
        if not (np.isfinite(r[i]) and np.isfinite(r[i-1])): continue
        if r[i] < 30 and r[i-1] >= 30: buy[i] = True
        elif r[i] > 70 and r[i-1] <= 70: sell[i] = True
    return buy, sell

def signals_breakout(closes, lb=20):
    if len(closes) < lb + 5:
        return np.zeros(len(closes), bool), np.zeros(len(closes), bool)
    buy = np.zeros(len(closes), bool); sell = np.zeros(len(closes), bool)
    for i in range(lb, len(closes)):
        hh = closes[i-lb:i].max()
        if closes[i] > hh: buy[i] = True
    return buy, sell

def signals_momentum(closes, lb=20):
    if len(closes) < lb + 2:
        return np.zeros(len(closes), bool), np.zeros(len(closes), bool)
    buy = np.zeros(len(closes), bool); sell = np.zeros(len(closes), bool)
    for i in range(lb, len(closes) - 1):
        if closes[i-lb] > 0:
            r = (closes[i] - closes[i-lb]) / closes[i-lb]
            if r > 0.05: buy[i] = True
    return buy, sell

def main():
    t0 = time.time()
    P("=" * 60)
    P("STAGE 17 — WALK-FORWARD FULL (all stocks)")
    P("=" * 60)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # Clear old
    cur.execute("DELETE FROM backtest_walkforward")
    con.commit()
    P("  cleared backtest_walkforward")

    # Get ALL stocks with >=150 days
    P("\n[1] Load stocks with >=150 days")
    stocks = cur.execute("""
        SELECT h.instrument_id, MAX(i.symbol) as symbol, COUNT(*) as n
        FROM market_history_records h
        INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
        LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
        WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
          AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
          AND h.volume > 0
        GROUP BY h.instrument_id HAVING COUNT(*) >= 150
    """).fetchall()
    P(f"  stocks: {len(stocks)}")

    if len(stocks) < 50:
        P("  insufficient"); return 1

    P("\n[2] Load 500-day history (window)")
    ids = [s["instrument_id"] for s in stocks]
    sym_map = {s["instrument_id"]: s["symbol"] for s in stocks}
    hist = {}
    for bi in range(0, len(ids), 100):
        chunk = ids[bi:bi+100]
        iph = ",".join(["?"] * len(chunk))
        q = ("WITH ranked AS ("
             "SELECT instrument_id, source_date_raw, close_price, "
             "ROW_NUMBER() OVER (PARTITION BY instrument_id ORDER BY source_date_raw DESC) as rn "
             "FROM market_history_records WHERE instrument_id IN (" + iph + ") AND volume > 0)"
             " SELECT instrument_id, source_date_raw, close_price FROM ranked WHERE rn <= 500"
             " ORDER BY instrument_id, source_date_raw")
        for r in cur.execute(q, chunk):
            hist.setdefault(r["instrument_id"], []).append((str(r["source_date_raw"]), float(r["close_price"] or 0)))
        if (bi // 100 + 1) % 5 == 0:
            P(f"  loaded {min(bi+100, len(ids))}/{len(ids)} ({int(time.time()-t0)}s)")
    P(f"  loaded: {len(hist)} stocks")

    # Run walk-forward
    P("\n[3] Run 4-fold walk-forward on all stocks")
    strategies = {"sma_cross": signals_sma, "rsi_reversal": signals_rsi,
                  "breakout_20": signals_breakout, "momentum_20": signals_momentum}

    INS = """INSERT INTO backtest_walkforward
        (run_date, strategy, symbol, fold, train_start, train_end,
         test_start, test_end, n_trades, win_rate_pct,
         total_return_pct, max_dd_pct, sharpe, calculated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)"""

    ts_now = datetime.now().isoformat()
    today = TS[:8]
    rows = []
    strategies_count = {s: 0 for s in strategies}
    processed = 0

    for iid, hist_list in hist.items():
        sym = sym_map.get(iid, "")
        if len(hist_list) < 200: continue
        dates = [h[0] for h in hist_list]
        closes = np.array([h[1] for h in hist_list])
        n = len(closes)
        if n < 200: continue

        fold_size = n // 5
        for strat_name, fn in strategies.items():
            for fold in range(4):
                train_end = (fold + 1) * fold_size
                test_start = train_end
                test_end = min(n, test_start + fold_size)
                if test_end - test_start < 20: continue
                try:
                    buy, sell = fn(closes[:test_end])
                    b = buy[test_start:test_end]
                    s_ = sell[test_start:test_end]
                    c = closes[test_start:test_end]
                    if len(c) < 10: continue
                    ret, trades, wins = simulate(c, b, s_)
                    if trades == 0: continue
                    peak = c[0]; mdd = 0
                    for p in c:
                        if p > peak: peak = p
                        dd = (peak - p) / peak * 100 if peak > 0 else 0
                        if dd > mdd: mdd = dd
                    wr = wins / trades * 100
                    rets = np.diff(c) / np.maximum(c[:-1], 1e-9)
                    rets = rets[np.isfinite(rets) & (np.abs(rets) < 0.5)]
                    sh = float(rets.mean() / (rets.std() + 1e-9) * np.sqrt(252)) if len(rets) > 2 else 0
                    rows.append((today, strat_name, sym, fold,
                                dates[0], dates[train_end-1] if train_end < len(dates) else dates[-1],
                                dates[test_start], dates[test_end-1] if test_end < len(dates) else dates[-1],
                                trades, round(wr, 1), round(ret, 2),
                                round(mdd, 2), round(sh, 3), ts_now))
                    strategies_count[strat_name] += 1
                except: pass

        processed += 1
        if processed % 100 == 0:
            P(f"  {processed}/{len(hist)} stocks — {sum(strategies_count.values())} results ({int(time.time()-t0)}s)")

    P(f"\n[4] Insert {len(rows)} results")
    if rows:
        cur.executemany(INS, rows)
        con.commit()

    P("\n" + "=" * 60)
    P("FINAL SUMMARY")
    P("=" * 60)
    P(f"  total results: {len(rows)}")
    P(f"  stocks processed: {processed}")

    P("\n  per strategy:")
    for r in cur.execute("""SELECT strategy, COUNT(*) as n,
        ROUND(AVG(total_return_pct), 2) as ret,
        ROUND(AVG(win_rate_pct), 1) as wr,
        ROUND(AVG(sharpe), 2) as sh
        FROM backtest_walkforward GROUP BY strategy ORDER BY ret DESC"""):
        P(f"    {r['strategy']:<15} n={r['n']:>5}  ret={r['ret']:>+7.2f}%  wr={r['wr']:>5.1f}%  sharpe={r['sh']}")

    P("\n  Top 10 stocks by total_return (SMA_CROSS):")
    for r in cur.execute("""SELECT symbol, ROUND(AVG(total_return_pct), 2) as ret,
        SUM(n_trades) as trades, ROUND(AVG(win_rate_pct), 1) as wr
        FROM backtest_walkforward WHERE strategy='sma_cross'
        GROUP BY symbol ORDER BY ret DESC LIMIT 10"""):
        P(f"    {r['symbol']:<14}  ret={r['ret']:>+7.2f}%  trades={r['trades']:>4}  wr={r['wr']:>5.1f}%")

    P(f"\n  elapsed: {int(time.time()-t0)}s")
    con.close()
    P("\n✅ STAGE 17 WALK-FORWARD FULL COMPLETE")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
