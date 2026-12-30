#!/usr/bin/env python3
"""STAGE 11 — INDUSTRY & COMPANY ANALYSIS"""
import sqlite3, json, time, sys
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/stage11")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)


def main():
    t0 = time.time()
    P("=" * 60)
    P("STAGE 11 — INDUSTRY & COMPANY ANALYSIS")
    P("Started: " + TS)
    P("=" * 60)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # §1 existing
    P("\n[1] Existing data")
    for t in ["industry_classifications", "industry_analysis_snapshots",
              "instruments", "market_history_records", "valuation_snapshots_v2"]:
        e = cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
        n = cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] if e else 0
        P("  " + t.ljust(40) + ("  " + str(n).rjust(6) if e else "  NO"))

    # §2 new tables
    P("\n[2] Create new tables")
    tables = {
        "industry_peer_comparison": """CREATE TABLE IF NOT EXISTS industry_peer_comparison (
            peer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_date TEXT, sector_name TEXT, symbol TEXT, instrument_id TEXT,
            market_cap REAL, mcap_rank_in_sector INTEGER,
            ret_1d REAL, ret_5d REAL, ret_20d REAL, ret_60d REAL,
            ret_20d_rank INTEGER, ret_5d_rank INTEGER,
            rsi_14 REAL, vs_sector_20d REAL, vs_market_20d REAL,
            peer_rank_score REAL, calculated_at TEXT)""",
        "industry_concentration": """CREATE TABLE IF NOT EXISTS industry_concentration (
            conc_id INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_date TEXT, sector_name TEXT, total_mcap REAL,
            n_companies INTEGER, top1_symbol TEXT, top1_mcap_pct REAL,
            top5_mcap_pct REAL, top10_mcap_pct REAL, hhi_index REAL,
            calculated_at TEXT)""",
        "industry_rotation_history": """CREATE TABLE IF NOT EXISTS industry_rotation_history (
            rot_id INTEGER PRIMARY KEY AUTOINCREMENT,
            trade_date TEXT, sector_name TEXT, avg_ret_1d REAL,
            n_stocks INTEGER, rank_in_day INTEGER, rotation_signal TEXT,
            calculated_at TEXT)""",
        "industry_correlation_matrix": """CREATE TABLE IF NOT EXISTS industry_correlation_matrix (
            corr_id INTEGER PRIMARY KEY AUTOINCREMENT,
            sector_name TEXT, symbol_a TEXT, symbol_b TEXT,
            correlation_60d REAL, n_days INTEGER, calculated_at TEXT)""",
        "company_industry_rankings": """CREATE TABLE IF NOT EXISTS company_industry_rankings (
            rank_id INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_date TEXT, sector_name TEXT, ranking_type TEXT,
            rank INTEGER, symbol TEXT, instrument_id TEXT,
            value REAL, close_price REAL, calculated_at TEXT)""",
    }
    for name, sql in tables.items():
        cur.execute(sql)
        cur.execute("DELETE FROM " + name)
        P("  " + name.ljust(40) + " OK (cleared)")
    con.commit()

    ts_now = datetime.now().isoformat()
    today = datetime.now().strftime("%Y-%m-%d")

    # §3 sectors
    P("\n[3] Load sectors")
    sector_stocks = defaultdict(list)
    for row in cur.execute("""
        SELECT instrument_id, symbol, sector_name
        FROM instruments
        WHERE symbol IS NOT NULL AND sector_name IS NOT NULL AND instrument_id IS NOT NULL
    """):
        sector_stocks[row["sector_name"]].append({
            "iid": row["instrument_id"], "symbol": row["symbol"],
        })
    P("  sectors: " + str(len(sector_stocks)) + "  stocks: " + str(sum(len(v) for v in sector_stocks.values())))

    # §4 valuation metrics
    P("\n[4] Load metrics")
    metrics = {}
    for row in cur.execute("""
        SELECT instrument_id, close_price, market_cap, ret_1d, ret_5d, ret_20d, ret_60d
        FROM valuation_snapshots_v2 WHERE close_price IS NOT NULL
    """):
        metrics[row["instrument_id"]] = {
            "close": float(row["close_price"] or 0),
            "mcap": float(row["market_cap"] or 0),
            "ret_1d": float(row["ret_1d"] or 0),
            "ret_5d": float(row["ret_5d"] or 0),
            "ret_20d": float(row["ret_20d"] or 0),
            "ret_60d": float(row["ret_60d"] or 0),
        }
    P("  metrics: " + str(len(metrics)))
    market_avg_20 = float(np.mean([m["ret_20d"] for m in metrics.values()])) if metrics else 0

    # §5 RSI
    P("\n[5] Load RSI")
    rsi = {}
    for row in cur.execute("SELECT symbol, result_json FROM indicator_calculation_runs WHERE calculation_key='RSI_14_1d'"):
        try:
            arr = json.loads(row["result_json"])
            if arr: rsi[row["symbol"]] = arr[-1]["value"]
        except: pass
    P("  RSI: " + str(len(rsi)))

    # §6 Peer comparison
    P("\n[6] Peer comparison")
    peer_rows = []
    for sector, stocks in sector_stocks.items():
        ps = []
        for s in stocks:
            iid = s["iid"]
            if iid not in metrics: continue
            m = metrics[iid]
            ps.append({"iid": iid, "symbol": s["symbol"], "mcap": m["mcap"],
                       "r1": m["ret_1d"], "r5": m["ret_5d"], "r20": m["ret_20d"], "r60": m["ret_60d"],
                       "rsi": rsi.get(s["symbol"])})
        if len(ps) < 2: continue
        avg_20 = float(np.mean([p["r20"] for p in ps]))
        by_mcap = sorted(ps, key=lambda x: -x["mcap"])
        mcap_rk = {p["iid"]: i+1 for i, p in enumerate(by_mcap)}
        by_r20 = sorted(ps, key=lambda x: -x["r20"])
        r20_rk = {p["iid"]: i+1 for i, p in enumerate(by_r20)}
        by_r5 = sorted(ps, key=lambda x: -x["r5"])
        r5_rk = {p["iid"]: i+1 for i, p in enumerate(by_r5)}
        n = len(ps)
        for p in ps:
            iid = p["iid"]
            s_mcap = (n - mcap_rk[iid] + 1) / n
            s_r20 = (n - r20_rk[iid] + 1) / n
            s_r5 = (n - r5_rk[iid] + 1) / n
            score = (s_mcap * 0.3 + s_r20 * 0.4 + s_r5 * 0.3) * 100
            peer_rows.append((today, sector, p["symbol"], iid, p["mcap"], mcap_rk[iid],
                              round(p["r1"], 3), round(p["r5"], 3), round(p["r20"], 3), round(p["r60"], 3),
                              r20_rk[iid], r5_rk[iid], round(p["rsi"], 2) if p["rsi"] else None,
                              round(p["r20"] - avg_20, 2), round(p["r20"] - market_avg_20, 2),
                              round(score, 1), ts_now))
    if peer_rows:
        cur.executemany("""INSERT INTO industry_peer_comparison
            (snapshot_date, sector_name, symbol, instrument_id, market_cap, mcap_rank_in_sector,
             ret_1d, ret_5d, ret_20d, ret_60d, ret_20d_rank, ret_5d_rank, rsi_14,
             vs_sector_20d, vs_market_20d, peer_rank_score, calculated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", peer_rows)
    con.commit()
    P("  peer_rows: " + str(len(peer_rows)))

    # §7 Concentration
    P("\n[7] Concentration")
    conc_rows = []
    for sector, stocks in sector_stocks.items():
        ps = [(s["symbol"], metrics[s["iid"]]["mcap"])
              for s in stocks if s["iid"] in metrics and metrics[s["iid"]]["mcap"] > 0]
        if len(ps) < 2: continue
        ps.sort(key=lambda x: -x[1])
        tot = sum(m for _, m in ps)
        if tot <= 0: continue
        top1 = ps[0]
        top5 = sum(m for _, m in ps[:5]) / tot * 100
        top10 = sum(m for _, m in ps[:10]) / tot * 100
        hhi = sum((m / tot * 100) ** 2 for _, m in ps)
        conc_rows.append((today, sector, tot, len(ps), top1[0],
                          round(top1[1] / tot * 100, 2),
                          round(top5, 2), round(top10, 2), round(hhi, 1), ts_now))
    if conc_rows:
        cur.executemany("""INSERT INTO industry_concentration
            (snapshot_date, sector_name, total_mcap, n_companies, top1_symbol,
             top1_mcap_pct, top5_mcap_pct, top10_mcap_pct, hhi_index, calculated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)""", conc_rows)
    con.commit()
    P("  concentration: " + str(len(conc_rows)))

    # §8 Load history for rotation + correlation
    P("\n[8] Load 60-day history for stocks with sector")
    iid_sector = {}
    for sector, stocks in sector_stocks.items():
        for s in stocks:
            iid_sector[s["iid"]] = sector

    sector_iids = list(iid_sector.keys())
    hist = defaultdict(dict)
    for bi in range(0, len(sector_iids), 200):
        chunk = sector_iids[bi:bi+200]
        iph = ",".join(["?"] * len(chunk))
        q = ("SELECT instrument_id, source_date_raw as d, close_price "
             "FROM market_history_records "
             "WHERE instrument_id IN (" + iph + ") AND volume > 0 "
             "AND source_date_raw >= ("
             "  SELECT source_date_raw FROM market_history_records h2 "
             "  WHERE h2.instrument_id = market_history_records.instrument_id "
             "  AND h2.volume > 0 ORDER BY h2.source_date_raw DESC LIMIT 1 OFFSET 59"
             ") ORDER BY instrument_id, source_date_raw")
        for row in cur.execute(q, chunk):
            hist[row["instrument_id"]][str(row["d"])] = float(row["close_price"] or 0)
        if (bi // 200 + 1) % 3 == 0:
            P("  loaded " + str(min(bi + 200, len(sector_iids))) + "/" + str(len(sector_iids)) + " (" + str(int(time.time() - t0)) + "s)")
    P("  stocks with history: " + str(len(hist)))

    # Pre-sort
    sorted_dates = {iid: sorted(d.keys()) for iid, d in hist.items()}
    pos_map = {iid: {d: i for i, d in enumerate(ds)} for iid, ds in sorted_dates.items()}

    all_dates = set()
    for iid, d in hist.items():
        all_dates.update(d.keys())
    all_dates = sorted(all_dates)
    P("  distinct dates: " + str(len(all_dates)))

    # §9 Rotation
    P("\n[9] Rotation history")
    rot_rows = []
    for date in all_dates:
        sec_rets = defaultdict(list)
        for iid, dc in hist.items():
            if date not in dc: continue
            pos = pos_map[iid].get(date)
            if pos is None or pos == 0: continue
            prev = sorted_dates[iid][pos - 1]
            c = dc[date]; pc = dc[prev]
            if pc <= 0: continue
            sec_rets[iid_sector[iid]].append((c - pc) / pc * 100)
        sec_avg = {s: float(np.mean(r)) for s, r in sec_rets.items() if r}
        if not sec_avg: continue
        ranked = sorted(sec_avg.items(), key=lambda x: -x[1])
        n_sectors = len(ranked)
        for rank, (sec, avg) in enumerate(ranked, 1):
            sig = "top_quintile" if rank <= n_sectors * 0.2 else (
                  "bottom_quintile" if rank > n_sectors * 0.8 else "middle")
            rot_rows.append((date, sec, round(avg, 3),
                             len(sec_rets[sec]), rank, sig, ts_now))
    if rot_rows:
        cur.executemany("""INSERT INTO industry_rotation_history
            (trade_date, sector_name, avg_ret_1d, n_stocks, rank_in_day, rotation_signal, calculated_at)
            VALUES (?,?,?,?,?,?,?)""", rot_rows)
    con.commit()
    P("  rotation rows: " + str(len(rot_rows)))

    # §10 Correlation intra-sector
    P("\n[10] Intra-sector correlation")
    corr_rows = []
    for sector, stocks in sector_stocks.items():
        ps = [(s["iid"], s["symbol"]) for s in stocks
              if s["iid"] in metrics and s["iid"] in hist]
        ps.sort(key=lambda x: -metrics[x[0]]["mcap"])
        top10 = ps[:10]
        if len(top10) < 2: continue
        # price series
        common = None
        for iid, _ in top10:
            ds = set(hist[iid].keys())
            common = ds if common is None else (common & ds)
        if not common or len(common) < 20: continue
        common = sorted(common)
        for i in range(len(top10)):
            for j in range(i + 1, len(top10)):
                ia, sa = top10[i]; ib, sb = top10[j]
                ca = [hist[ia][d] for d in common]
                cb = [hist[ib][d] for d in common]
                ra = np.diff(ca) / np.maximum(ca[:-1], 1e-9)
                rb = np.diff(cb) / np.maximum(cb[:-1], 1e-9)
                valid = np.isfinite(ra) & np.isfinite(rb) & (np.abs(ra) < 0.5) & (np.abs(rb) < 0.5)
                if valid.sum() < 20: continue
                c = float(np.corrcoef(ra[valid], rb[valid])[0, 1])
                if not np.isfinite(c): continue
                corr_rows.append((sector, sa, sb, round(c, 4), len(common), ts_now))
    if corr_rows:
        cur.executemany("""INSERT INTO industry_correlation_matrix
            (sector_name, symbol_a, symbol_b, correlation_60d, n_days, calculated_at)
            VALUES (?,?,?,?,?,?)""", corr_rows)
    con.commit()
    P("  correlations: " + str(len(corr_rows)))

    # §11 Rankings
    P("\n[11] Company rankings")
    rank_rows = []
    for sector, stocks in sector_stocks.items():
        ps = []
        for s in stocks:
            iid = s["iid"]
            if iid not in metrics: continue
            m = metrics[iid]
            ps.append({"iid": iid, "symbol": s["symbol"],
                       "mcap": m["mcap"], "r20": m["ret_20d"], "r5": m["ret_5d"],
                       "rsi": rsi.get(s["symbol"]), "close": m["close"]})
        if len(ps) < 2: continue
        for rt, kf, vf in [
            ("top_market_cap", lambda x: -x["mcap"], lambda x: x["mcap"]),
            ("top_ret_20d", lambda x: -x["r20"], lambda x: x["r20"]),
            ("top_ret_5d", lambda x: -x["r5"], lambda x: x["r5"]),
            ("top_rsi", lambda x: -(x["rsi"] or 0), lambda x: x["rsi"] or 0),
        ]:
            top5 = sorted(ps, key=kf)[:5]
            for rk, p in enumerate(top5, 1):
                rank_rows.append((today, sector, rt, rk, p["symbol"], p["iid"],
                                  round(vf(p), 2), p["close"], ts_now))
    if rank_rows:
        cur.executemany("""INSERT INTO company_industry_rankings
            (snapshot_date, sector_name, ranking_type, rank, symbol, instrument_id,
             value, close_price, calculated_at) VALUES (?,?,?,?,?,?,?,?,?)""", rank_rows)
    con.commit()
    P("  rankings: " + str(len(rank_rows)))

    # §12 AWAITING
    P("\n[12] AWAITING_SOURCE")
    awaiting = [
        "value_chain_analysis (requires product mix + supplier data)",
        "margin_analysis (requires D10 financials — AWAITING)",
        "cyclical_analysis (requires macro + financials)",
        "supply_chain_analysis (requires supplier/customer data)",
        "industry_export_import (requires D19 customs data)",
    ]
    for a in awaiting: P("  " + a)

    # §13 JSON
    P("\n[13] JSON export")
    jdir = OUT / "dashboards"
    jdir.mkdir(exist_ok=True)
    def dump(sql, fn):
        rows = [dict(r) for r in cur.execute(sql).fetchall()]
        (jdir / fn).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
        return len(rows)
    n1 = dump("SELECT * FROM industry_peer_comparison ORDER BY peer_rank_score DESC LIMIT 100", "01_peer_comparison.json")
    n2 = dump("SELECT * FROM industry_concentration ORDER BY hhi_index DESC", "02_concentration.json")
    n3 = dump("SELECT * FROM industry_rotation_history WHERE trade_date = (SELECT MAX(trade_date) FROM industry_rotation_history) ORDER BY rank_in_day", "03_rotation_latest.json")
    n4 = dump("SELECT * FROM industry_correlation_matrix ORDER BY correlation_60d DESC LIMIT 100", "04_high_correlation.json")
    n5 = dump("SELECT * FROM company_industry_rankings WHERE ranking_type='top_ret_20d' ORDER BY sector_name, rank LIMIT 100", "05_rankings.json")
    P("  JSON: " + str(n1) + " peer, " + str(n2) + " conc, " + str(n3) + " rot, " + str(n4) + " corr, " + str(n5) + " rank")

    # §14 Report
    P("\n[14] Report")
    P("\n  Top 10 peer_rank_score:")
    for r in cur.execute("SELECT symbol, sector_name, peer_rank_score, vs_sector_20d FROM industry_peer_comparison ORDER BY peer_rank_score DESC LIMIT 10"):
        P("    " + str(r["symbol"]).ljust(12) + " " + str(r["sector_name"])[:22].ljust(22) + " score=" + format(r["peer_rank_score"], ".0f") + " vs_sector=" + format(r["vs_sector_20d"], "+.1f") + "%")
    P("\n  Most concentrated (HHI):")
    for r in cur.execute("SELECT sector_name, n_companies, hhi_index, top1_symbol, top1_mcap_pct FROM industry_concentration ORDER BY hhi_index DESC LIMIT 5"):
        P("    " + str(r["sector_name"])[:32].ljust(32) + " HHI=" + format(r["hhi_index"], ".0f") + " top1=" + str(r["top1_symbol"]) + " (" + format(r["top1_mcap_pct"], ".1f") + "%)")
    P("\n  Sector rotation (latest date top 5):")
    ld = cur.execute("SELECT MAX(trade_date) FROM industry_rotation_history").fetchone()
    if ld and ld[0]:
        for r in cur.execute("SELECT sector_name, avg_ret_1d, rank_in_day FROM industry_rotation_history WHERE trade_date=? ORDER BY rank_in_day LIMIT 5", (ld[0],)):
            P("    " + str(r["sector_name"])[:32].ljust(32) + " avg=" + format(r["avg_ret_1d"], "+.2f") + "% rank=" + str(r["rank_in_day"]))
    P("\n  Highest correlation pairs:")
    for r in cur.execute("SELECT symbol_a, symbol_b, correlation_60d, sector_name FROM industry_correlation_matrix ORDER BY correlation_60d DESC LIMIT 5"):
        P("    " + str(r["symbol_a"]).ljust(10) + " / " + str(r["symbol_b"]).ljust(10) + " corr=" + format(r["correlation_60d"], ".3f") + " [" + str(r["sector_name"])[:20] + "]")

    # §15 FINAL
    P("\n" + "=" * 60)
    P("FINAL SUMMARY")
    P("=" * 60)
    P("  peer_comparison:       " + str(len(peer_rows)))
    P("  concentration:         " + str(len(conc_rows)))
    P("  rotation:              " + str(len(rot_rows)) + " rows, " + str(len(all_dates)) + " dates")
    P("  correlations:          " + str(len(corr_rows)))
    P("  rankings:              " + str(len(rank_rows)))
    P("  awaiting_source:       " + str(len(awaiting)))
    P("  elapsed:               " + str(int(time.time() - t0)) + "s")
    P("\n✅ STAGE 11 COMPLETE")

    con.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
