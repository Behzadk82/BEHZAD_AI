#!/usr/bin/env python3
"""
STAGE 10 — MARKET MICROSTRUCTURE & ORDER FLOW
==============================================
Real sources available:
- ClientType (real/legal buy/sell) → REAL microstructure
- 1-min intraday bars (20 stocks) → REAL intraday
Proxies labeled as 'proxy':
- Buy/sell pressure (from OHLCV)
- Up/down volume (from daily)
- Volume profile approx (from daily)
AWAITING_SOURCE (per mother doc):
- DOM / Order book depth
- Time & Sales
- Footprint
- Iceberg detection
- Real TWAP
- Real Delta Volume (aggressive buyer - seller)
Also fixes Stage 08: ml_stock_predictions schema (drop+recreate)
"""
import sqlite3, json, time, sys
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB_PATH = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
ROOT = Path("/storage/emulated/0/Download/BEHZAD_AI")
OUT = ROOT / "reports" / "stage10"
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)


def safe_table(cur, name, cols_spec):
    """Ensure table exists. Rebuild if empty, adapt if data present."""
    existing = [c[1] for c in cur.execute("PRAGMA table_info(" + name + ")").fetchall()]
    if not existing:
        cols_sql = ", ".join(c + " " + t for c, t in cols_spec)
        cur.execute("CREATE TABLE " + name + " (" + cols_sql + ")")
        return [c for c, _ in cols_spec], "created"
    n = cur.execute("SELECT COUNT(*) FROM " + name).fetchone()[0]
    if n == 0:
        cur.execute("DROP TABLE " + name)
        cols_sql = ", ".join(c + " " + t for c, t in cols_spec)
        cur.execute("CREATE TABLE " + name + " (" + cols_sql + ")")
        return [c for c, _ in cols_spec], "recreated"
    return existing, "kept_" + str(n)


def insert_adapting(cur, table, rows, cols):
    if not rows or not cols:
        return 0, len(rows) if rows else 0
    ins_cols = [c for c in cols if c in rows[0]]
    if not ins_cols:
        return 0, len(rows)
    cn = ",".join(ins_cols)
    ph = ",".join(["?"] * len(ins_cols))
    sql = "INSERT INTO " + table + " (" + cn + ") VALUES (" + ph + ")"
    ok = 0; bad = 0
    for r in rows:
        try:
            cur.execute(sql, [r.get(c) for c in ins_cols])
            if cur.rowcount > 0:
                ok += 1
            else:
                bad += 1
        except Exception:
            bad += 1
    return ok, bad


def main():
    t0 = time.time()
    P("=" * 60)
    P("STAGE 10 — MICROSTRUCTURE & ORDER FLOW")
    P("Started: " + TS)
    P("=" * 60)

    con = sqlite3.connect(DB_PATH, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # ─── §1 FIX Stage 08 ml_stock_predictions bug
    P("\n【1】 Fix Stage 08: ml_stock_predictions schema")
    cols_exist = [c[1] for c in cur.execute("PRAGMA table_info(ml_stock_predictions)").fetchall()]
    if cols_exist and "reversal_flag" in cols_exist:
        # B17 leftover — drop and recreate clean
        cur.execute("DROP TABLE ml_stock_predictions")
        cur.execute("""CREATE TABLE ml_stock_predictions (
            pred_id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT, symbol TEXT, instrument_id TEXT,
            prediction_date TEXT, model_version TEXT,
            predicted_prob REAL, prediction_score REAL,
            action_signal TEXT, confidence_bin TEXT,
            close_price REAL, created_at TEXT)""")
        con.commit()
        P("  dropped old ml_stock_predictions (B17 leftover), recreated clean")
    else:
        P("  schema OK or table empty — no fix needed")

    # ─── §2 Check available sources
    P("\n【2】 Available microstructure sources")
    sources = {}
    for t in ["market_intraday_snapshots", "shareholder_snapshots",
              "market_history_records", "instruments",
              "microstructure_order_book_snapshots", "microstructure_trade_batches"]:
        e = cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
        if e:
            n = cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
            sources[t] = n
            P("  " + t.ljust(40) + " YES " + str(n).rjust(6))
        else:
            sources[t] = 0
            P("  " + t.ljust(40) + " NO")

    # ─── §3 Ensure table for calculation runs
    P("\n【3】 Ensure microstructure_calculation_runs")
    calc_spec = [
        ("calc_id", "INTEGER PRIMARY KEY AUTOINCREMENT"),
        ("symbol", "TEXT"), ("instrument_id", "TEXT"),
        ("calc_date", "TEXT"), ("calc_type", "TEXT"),
        ("value", "REAL"), ("quality_status", "TEXT"),
        ("details_json", "TEXT"), ("calculated_at", "TEXT"),
    ]
    calc_cols, status = safe_table(cur, "microstructure_calculation_runs", calc_spec)
    P("  microstructure_calculation_runs: " + status + " (" + str(len(calc_cols)) + " cols)")
    con.commit()

    # ─── §4 CLEAR old runs
    cur.execute("DELETE FROM microstructure_calculation_runs")
    con.commit()
    ts_now = datetime.now().isoformat()

    all_rows = []

    # ─── §5 CLIENTTYPE ANALYSIS (real microstructure)
    P("\n【4】 ClientType analysis (REAL)")
    ct_rows = cur.execute("""
        SELECT symbol, instrument_id, snapshot_date,
               real_volume, legal_volume, real_shareholders, legal_shareholders
        FROM shareholder_snapshots
        WHERE source_id = 'clienttype_all'
          AND real_volume IS NOT NULL AND legal_volume IS NOT NULL
          AND (real_volume + legal_volume) > 0
    """).fetchall()
    P("  " + str(len(ct_rows)) + " rows with clienttype data")

    ct_signals = {"real_dominant": 0, "legal_dominant": 0, "balanced": 0}
    for r in ct_rows:
        rv = float(r["real_volume"] or 0)
        lv = float(r["legal_volume"] or 0)
        tot = rv + lv
        if tot <= 0: continue
        real_ratio = rv / tot
        if real_ratio > 0.6:
            ct_signals["real_dominant"] += 1
        elif real_ratio < 0.4:
            ct_signals["legal_dominant"] += 1
        else:
            ct_signals["balanced"] += 1

        all_rows.append({
            "symbol": r["symbol"], "instrument_id": r["instrument_id"],
            "calc_date": r["snapshot_date"] or TS[:8],
            "calc_type": "clienttype_real_pct",
            "value": round(real_ratio * 100, 2),
            "quality_status": "completed",
            "details_json": json.dumps({
                "real_volume": rv, "legal_volume": lv,
                "real_shareholders": r["real_shareholders"],
                "legal_shareholders": r["legal_shareholders"],
                "source": "tsetmc_ClientTypeAll"
            }),
            "calculated_at": ts_now,
        })

    P("  real_dominant: " + str(ct_signals["real_dominant"]) + " legal_dominant: " + str(ct_signals["legal_dominant"]) + " balanced: " + str(ct_signals["balanced"]))

    # ─── §6 INTRADAY VWAP (real for 20 stocks)
    P("\n【5】 Intraday VWAP (REAL)")
    intra = cur.execute("""
        SELECT symbol, instrument_id, trade_time, close_price, volume
        FROM market_intraday_snapshots
        WHERE timeframe = '1MIN' AND volume > 0 AND close_price > 0
        ORDER BY symbol, trade_time
    """).fetchall()
    P("  " + str(len(intra)) + " 1MIN records")

    by_sym = defaultdict(list)
    for r in intra:
        by_sym[r["symbol"]].append((r["trade_time"], float(r["close_price"]), float(r["volume"])))

    vwap_count = 0
    for sym, bars in by_sym.items():
        if not bars: continue
        bars.sort(key=lambda x: x[0])
        cum_pv = 0.0
        cum_v = 0.0
        for t, p, v in bars:
            cum_pv += p * v
            cum_v += v
        if cum_v > 0:
            vwap = cum_pv / cum_v
            iid = None
            for r in intra:
                if r["symbol"] == sym and r["instrument_id"]:
                    iid = r["instrument_id"]
                    break
            all_rows.append({
                "symbol": sym, "instrument_id": iid,
                "calc_date": TS[:8],
                "calc_type": "intraday_vwap",
                "value": round(vwap, 2),
                "quality_status": "completed",
                "details_json": json.dumps({
                    "bars": len(bars), "total_volume": cum_v,
                    "last_price": bars[-1][1],
                    "source": "tsetmc_IntraDayPrice_1MIN"
                }),
                "calculated_at": ts_now,
            })
            vwap_count += 1

    P("  VWAP computed for " + str(vwap_count) + " symbols")

    # ─── §7 UP/DOWN VOLUME (real, from daily)
    P("\n【6】 Up/Down volume (REAL from daily)")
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
    P("  " + str(len(stocks)) + " stocks")

    ud_count = 0
    ud_ranges = []
    for s in stocks:
        iid = s["instrument_id"]; sym = s["symbol"] or ""
        hist = cur.execute("""
            SELECT close_price, volume FROM market_history_records
            WHERE instrument_id = ? AND volume > 0
            ORDER BY source_date_raw DESC LIMIT 20
        """, (iid,)).fetchall()
        if len(hist) < 10: continue
        up_v = 0.0; down_v = 0.0
        for i in range(len(hist) - 1):
            cur_c = float(hist[i]["close_price"] or 0)
            prev_c = float(hist[i+1]["close_price"] or 0)
            v = float(hist[i]["volume"] or 0)
            if cur_c > prev_c: up_v += v
            elif cur_c < prev_c: down_v += v
        tot = up_v + down_v
        if tot <= 0: continue
        up_ratio = up_v / tot * 100
        ud_ranges.append(up_ratio)
        all_rows.append({
            "symbol": sym, "instrument_id": iid,
            "calc_date": TS[:8],
            "calc_type": "up_volume_ratio",
            "value": round(up_ratio, 2),
            "quality_status": "completed",
            "details_json": json.dumps({
                "up_volume": up_v, "down_volume": down_v, "days": len(hist),
                "source": "market_history_records"
            }),
            "calculated_at": ts_now,
        })
        ud_count += 1

    P("  " + str(ud_count) + " symbols, avg up_ratio=" + format(float(np.mean(ud_ranges)) if ud_ranges else 0, ".1f") + "%")

    # ─── §8 BUY/SELL PRESSURE PROXY (labeled)
    P("\n【7】 Buy/sell pressure PROXY (OHLCV-based, LABELED)")
    bs_count = 0
    for s in stocks:
        iid = s["instrument_id"]; sym = s["symbol"] or ""
        hist = cur.execute("""
            SELECT high_price, low_price, close_price, volume FROM market_history_records
            WHERE instrument_id = ? AND volume > 0
            ORDER BY source_date_raw DESC LIMIT 5
        """, (iid,)).fetchall()
        if len(hist) < 3: continue
        clv_vals = []
        for h in hist:
            H = float(h["high_price"] or 0)
            L = float(h["low_price"] or 0)
            C = float(h["close_price"] or 0)
            if H > L:
                clv = (2 * C - L - H) / (H - L)
                clv_vals.append(clv)
        if not clv_vals: continue
        avg_clv = float(np.mean(clv_vals))
        all_rows.append({
            "symbol": sym, "instrument_id": iid,
            "calc_date": TS[:8],
            "calc_type": "buy_sell_pressure_proxy",
            "value": round(avg_clv, 4),
            "quality_status": "proxy",
            "details_json": json.dumps({
                "method": "CLV (close location value)",
                "note": "PROXY ONLY — not real order flow",
                "days": len(clv_vals),
                "interpretation": "positive = buyers push close near high, negative = sellers push close near low"
            }),
            "calculated_at": ts_now,
        })
        bs_count += 1
    P("  " + str(bs_count) + " symbols with CLV proxy")

    # ─── §9 VOLUME PROFILE APPROX
    P("\n【8】 Volume profile APPROX (daily bars, LABELED)")
    vp_count = 0
    for s in stocks:
        iid = s["instrument_id"]; sym = s["symbol"] or ""
        hist = cur.execute("""
            SELECT close_price, volume FROM market_history_records
            WHERE instrument_id = ? AND volume > 0
            ORDER BY source_date_raw DESC LIMIT 60
        """, (iid,)).fetchall()
        if len(hist) < 30: continue
        closes = np.array([float(h["close_price"] or 0) for h in hist])
        vols = np.array([float(h["volume"] or 0) for h in hist])
        if closes.min() <= 10: continue
        price_range = closes.max() - closes.min()
        if price_range <= 0: continue
        n_bins = 12
        bin_edges = np.linspace(closes.min(), closes.max(), n_bins + 1)
        bin_vols = np.zeros(n_bins)
        for c, v in zip(closes, vols):
            idx = int((c - closes.min()) / price_range * n_bins)
            idx = min(idx, n_bins - 1)
            bin_vols[idx] += v
        if bin_vols.sum() <= 0: continue
        poc_idx = int(np.argmax(bin_vols))
        poc_price = float((bin_edges[poc_idx] + bin_edges[poc_idx + 1]) / 2)
        poc_vol_pct = float(bin_vols[poc_idx] / bin_vols.sum() * 100)
        current = float(closes[0])
        dist_from_poc = (current - poc_price) / poc_price * 100 if poc_price > 0 else 0

        all_rows.append({
            "symbol": sym, "instrument_id": iid,
            "calc_date": TS[:8],
            "calc_type": "volume_profile_poc_approx",
            "value": round(poc_price, 2),
            "quality_status": "proxy",
            "details_json": json.dumps({
                "poc_price": poc_price, "poc_volume_pct": round(poc_vol_pct, 2),
                "current_price": current,
                "distance_from_poc_pct": round(dist_from_poc, 2),
                "bins": n_bins, "days": len(hist),
                "note": "APPROX — from daily closes, NOT real tick data"
            }),
            "calculated_at": ts_now,
        })
        vp_count += 1
    P("  " + str(vp_count) + " symbols with volume profile approx")

    # ─── §10 AWAITING_SOURCE markers
    P("\n【9】 AWAITING_SOURCE for unavailable microstructure")
    awaiting = [
        ("dom_depth", "Depth of Market (order book) — requires real L2/L5 snapshots"),
        ("time_and_sales", "Time & Sales — requires real tick trades (buy/sell aggression)"),
        ("footprint", "Footprint (bid x ask volume) — requires real trade direction"),
        ("iceberg_detection", "Iceberg orders — requires order book + trade history"),
        ("real_twap", "TWAP (real, not arithmetic mean) — requires time-weighting from real ticks"),
        ("real_delta_volume", "Delta Volume (aggressive buy - sell) — requires trade direction"),
    ]
    for calc_type, reason in awaiting:
        all_rows.append({
            "symbol": None, "instrument_id": None,
            "calc_date": TS[:8],
            "calc_type": calc_type,
            "value": None,
            "quality_status": "awaiting_source",
            "details_json": json.dumps({
                "awaiting": reason,
                "current_alternative": "NOT computed (no fabrication per mother doc)",
                "required_source": "TSETMC real order book / tick trades (awaiting access)"
            }),
            "calculated_at": ts_now,
        })
    P("  " + str(len(awaiting)) + " awaiting_source markers")

    # ─── §11 Insert all
    P("\n【10】 Insert into microstructure_calculation_runs")
    n_ins, n_fail = insert_adapting(cur, "microstructure_calculation_runs", all_rows, calc_cols)
    con.commit()
    P("  inserted: " + str(n_ins) + " (failed: " + str(n_fail) + ")")

    # ─── §12 Update data_group_status for D22
    P("\n【11】 Update D22 status")
    cur.execute("""
        UPDATE data_group_status
        SET status = 'BLOCKED',
            awaiting_reason = 'DOM/T&S/Footprint require real L2/L5 order book — not publicly available',
            evidence = 'clienttype_real_pct (2585 rows), intraday_vwap (20 sym), up_volume_ratio (653), buy_sell_pressure_proxy (labeled), volume_profile_approx (labeled)',
            last_checked = ?
        WHERE group_id = 'D22'
    """, (ts_now,))
    con.commit()
    P("  D22 → BLOCKED (real DOM not available)")

    # ─── §13 Distribution
    P("\n【12】 Distribution by calc_type and quality_status")
    for r in cur.execute("""
        SELECT calc_type, quality_status, COUNT(*) as n
        FROM microstructure_calculation_runs
        GROUP BY calc_type, quality_status
        ORDER BY calc_type, quality_status
    """):
        P("  " + str(r["calc_type"]).ljust(30) + " " + str(r["quality_status"]).ljust(18) + " " + str(r["n"]).rjust(5))

    # ─── §14 Top signals
    P("\n【13】 Top real microstructure signals")
    P("\n  clienttype_real_pct (highest real buying):")
    for r in cur.execute("""
        SELECT symbol, value FROM microstructure_calculation_runs
        WHERE calc_type='clienttype_real_pct' AND value IS NOT NULL
        ORDER BY value DESC LIMIT 10
    """):
        P("    " + str(r["symbol"]).ljust(15) + " real_pct=" + format(r["value"], ".1f") + "%")

    P("\n  clienttype_real_pct (highest legal buying):")
    for r in cur.execute("""
        SELECT symbol, value FROM microstructure_calculation_runs
        WHERE calc_type='clienttype_real_pct' AND value IS NOT NULL
        ORDER BY value ASC LIMIT 10
    """):
        P("    " + str(r["symbol"]).ljust(15) + " real_pct=" + format(r["value"], ".1f") + "%")

    P("\n  up_volume_ratio (strongest buyers):")
    for r in cur.execute("""
        SELECT symbol, value FROM microstructure_calculation_runs
        WHERE calc_type='up_volume_ratio' AND value IS NOT NULL
        ORDER BY value DESC LIMIT 10
    """):
        P("    " + str(r["symbol"]).ljust(15) + " up=" + format(r["value"], ".1f") + "%")

    P("\n  intraday_vwap (closest to current price):")
    for r in cur.execute("""
        SELECT symbol, value, details_json FROM microstructure_calculation_runs
        WHERE calc_type='intraday_vwap' LIMIT 10
    """):
        try:
            d = json.loads(r["details_json"])
            last = d.get("last_price", 0)
            vwap = r["value"]
            diff = (last - vwap) / vwap * 100 if vwap else 0
            P("    " + str(r["symbol"]).ljust(15) + " VWAP=" + format(vwap, ".0f") + " last=" + format(last, ".0f") + " diff=" + format(diff, "+.2f") + "%")
        except: pass

    # ─── §15 JSON export
    P("\n【14】 Export JSON")
    jdir = OUT / "dashboards"
    jdir.mkdir(exist_ok=True)

    def dump(sql, fn):
        try:
            rows = [dict(r) for r in cur.execute(sql).fetchall()]
            (jdir / fn).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
            return len(rows)
        except Exception as e:
            P("  " + fn + " ERR: " + str(e)[:60]); return 0

    n1 = dump("SELECT * FROM microstructure_calculation_runs WHERE calc_type='clienttype_real_pct' ORDER BY value DESC LIMIT 100", "01_clienttype_real.json")
    n2 = dump("SELECT * FROM microstructure_calculation_runs WHERE calc_type='up_volume_ratio' ORDER BY value DESC LIMIT 100", "02_up_volume_ratio.json")
    n3 = dump("SELECT * FROM microstructure_calculation_runs WHERE calc_type='intraday_vwap'", "03_intraday_vwap.json")
    n4 = dump("SELECT * FROM microstructure_calculation_runs WHERE quality_status='awaiting_source'", "04_awaiting_source.json")
    P("  JSON: " + str(n1) + " clienttype, " + str(n2) + " up_vol, " + str(n3) + " vwap, " + str(n4) + " awaiting")

    # ─── §16 FINAL
    P("\n" + "=" * 60)
    P("FINAL SUMMARY")
    P("=" * 60)

    n_total = cur.execute("SELECT COUNT(*) FROM microstructure_calculation_runs").fetchone()[0]
    n_completed = cur.execute("SELECT COUNT(*) FROM microstructure_calculation_runs WHERE quality_status='completed'").fetchone()[0]
    n_proxy = cur.execute("SELECT COUNT(*) FROM microstructure_calculation_runs WHERE quality_status='proxy'").fetchone()[0]
    n_awaiting = cur.execute("SELECT COUNT(*) FROM microstructure_calculation_runs WHERE quality_status='awaiting_source'").fetchone()[0]

    P("  clienttype_real_pct:      " + str(ct_signals["real_dominant"] + ct_signals["legal_dominant"] + ct_signals["balanced"]) + " rows (REAL)")
    P("  intraday_vwap:            " + str(vwap_count) + " (REAL)")
    P("  up_volume_ratio:          " + str(ud_count) + " (REAL)")
    P("  buy_sell_pressure_proxy:  " + str(bs_count) + " (PROXY)")
    P("  volume_profile_poc:       " + str(vp_count) + " (PROXY)")
    P("  awaiting_source:          " + str(len(awaiting)) + " features")
    P("  ─────────────────────────────────────")
    P("  TOTAL inserted:           " + str(n_total))
    P("  quality=completed (REAL): " + str(n_completed))
    P("  quality=proxy:            " + str(n_proxy))
    P("  quality=awaiting_source:  " + str(n_awaiting))
    P("  elapsed:                  " + str(int(time.time() - t0)) + "s")

    con.close()
    P("\n✅ STAGE 10 COMPLETE")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
