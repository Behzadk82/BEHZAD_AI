#!/usr/bin/env python3
"""STAGE 19 — Final Signal Combination"""
import sqlite3, json, sys, time
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/stage19")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)

def normalize_score(v, lo, hi):
    """map [lo, hi] → [0, 100]"""
    if v is None or not np.isfinite(v): return 50.0
    if hi == lo: return 50.0
    return max(0.0, min(100.0, (v - lo) / (hi - lo) * 100))

def main():
    t0 = time.time()
    P("=" * 60)
    P("STAGE 19 — FINAL SIGNAL COMBINATION")
    P("=" * 60)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # 1. Table
    P("\n[1] Create table")
    cur.execute("""CREATE TABLE IF NOT EXISTS final_signals (
        sig_id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_date TEXT, symbol TEXT, instrument_id TEXT,
        close_price REAL,
        ml_score REAL, arima_score REAL, risk_score REAL,
        industry_score REAL, sentiment_score REAL,
        final_score REAL, action TEXT, confidence TEXT,
        rank INTEGER, reasons_json TEXT, calculated_at TEXT)""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_fs_action ON final_signals(action)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_fs_score ON final_signals(final_score)")
    cur.execute("DELETE FROM final_signals")
    con.commit()
    P("  final_signals ready")

    # 2. Load ML predictions (latest run)
    P("\n[2] Load ML predictions")
    ml_run = cur.execute("SELECT run_id FROM ml_stock_predictions ORDER BY pred_id DESC LIMIT 1").fetchone()
    if not ml_run:
        P("  no ML predictions"); return 1
    run_id = ml_run[0]
    P("  run_id: " + run_id)
    ml_data = {}
    for r in cur.execute("SELECT symbol, prediction_score, predicted_prob, action_signal, confidence_bin, close_price FROM ml_stock_predictions WHERE run_id = ?", (run_id,)):
        ml_data[r["symbol"]] = {
            "score": float(r["prediction_score"] or 0),
            "prob": float(r["predicted_prob"] or 0),
            "action": r["action_signal"],
            "conf": r["confidence_bin"],
            "close": float(r["close_price"] or 0),
        }
    P("  " + str(len(ml_data)) + " ML predictions")

    # 3. Load ARIMA forecasts
    P("\n[3] Load ARIMA")
    arima_data = {}
    for r in cur.execute("SELECT symbol, change_5d_pct, last_price, forecast_5d FROM arima_forecasts"):
        arima_data[r["symbol"]] = {
            "change_5d": float(r["change_5d_pct"] or 0),
            "last": float(r["last_price"] or 0),
            "forecast": float(r["forecast_5d"] or 0),
        }
    P("  " + str(len(arima_data)) + " ARIMA")

    # 4. Load Risk metrics
    P("\n[4] Load Risk metrics")
    risk_data = {}
    for r in cur.execute("SELECT symbol, sharpe, sortino, ann_vol_pct, max_drawdown_pct, beta FROM risk_metrics_snapshots"):
        risk_data[r["symbol"]] = {
            "sharpe": float(r["sharpe"] or 0),
            "sortino": float(r["sortino"] or 0),
            "vol": float(r["ann_vol_pct"] or 50),
            "mdd": float(r["max_drawdown_pct"] or -50),
            "beta": float(r["beta"] or 1),
        }
    P("  " + str(len(risk_data)) + " risk")

    # 5. Load Industry rotation (latest)
    P("\n[5] Load Industry rotation (latest date)")
    latest_rot_date = cur.execute("SELECT MAX(trade_date) FROM industry_rotation_history").fetchone()[0]
    industry_rank = {}
    if latest_rot_date:
        for r in cur.execute("""SELECT sector_name, rank_in_day, avg_ret_1d, rotation_signal
            FROM industry_rotation_history WHERE trade_date = ?""", (latest_rot_date,)):
            industry_rank[r["sector_name"]] = {
                "rank": int(r["rank_in_day"] or 999),
                "ret": float(r["avg_ret_1d"] or 0),
                "signal": r["rotation_signal"],
            }
    P("  latest date: " + str(latest_rot_date) + "  industries: " + str(len(industry_rank)))

    # Map symbol → sector
    sym_sector = {}
    for r in cur.execute("SELECT symbol, sector_name FROM instruments WHERE symbol IS NOT NULL AND sector_name IS NOT NULL"):
        sym_sector[r["symbol"]] = r["sector_name"]

    # 6. Load Sentiment (latest per symbol)
    P("\n[6] Load Sentiment")
    sentiment_data = {}
    for r in cur.execute("""SELECT entity_id, avg_sentiment, news_count
        FROM market_sentiment_observations WHERE entity_type='symbol'
        ORDER BY obs_date DESC"""):
        sym = r["entity_id"]
        if sym not in sentiment_data:
            sentiment_data[sym] = {
                "sentiment": float(r["avg_sentiment"] or 0),
                "news_count": int(r["news_count"] or 0),
            }
    P("  " + str(len(sentiment_data)) + " sentiment symbols")

    # 7. Load valuation for close price
    valuation_data = {}
    for r in cur.execute("SELECT symbol, close_price, market_cap, ret_1d, ret_20d FROM valuation_snapshots_v2 WHERE close_price IS NOT NULL"):
        valuation_data[r["symbol"]] = {
            "close": float(r["close_price"] or 0),
            "mcap": float(r["market_cap"] or 0),
            "ret_1d": float(r["ret_1d"] or 0),
            "ret_20d": float(r["ret_20d"] or 0),
        }
    P("  " + str(len(valuation_data)) + " valuation")

    # 8. Combine
    P("\n[8] Combine signals")

    # Get all symbols with ML data (they have the base)
    symbols = list(ml_data.keys())
    P("  base symbols (from ML): " + str(len(symbols)))

    all_scores = []
    for sym in symbols:
        ml = ml_data[sym]
        ar = arima_data.get(sym, {})
        rk = risk_data.get(sym, {})
        se = sentiment_data.get(sym, {})
        val = valuation_data.get(sym, {})
        sec = sym_sector.get(sym, "")
        ir = industry_rank.get(sec, {})

        # Component scores (0-100)

        # ML score (already 0-100)
        ml_score = ml.get("score", 50)

        # ARIMA score: -5% → 0, +5% → 100
        arima_change = ar.get("change_5d", 0)
        arima_score = normalize_score(arima_change, -5, 5)

        # Risk score: combine Sharpe + low vol
        # Sharpe: 0→0, 3→100; vol: 20%→100, 100%→0
        sharpe_s = normalize_score(rk.get("sharpe", 0), 0, 3)
        vol_s = normalize_score(100 - rk.get("vol", 50), 0, 80)
        risk_score = (sharpe_s + vol_s) / 2

        # Industry score: rank 1 → 100, rank 50 → 0
        if ir:
            industry_score = normalize_score(60 - ir.get("rank", 30), 0, 60)
        else:
            industry_score = 50

        # Sentiment score: -0.5→0, +0.5→100 (default 50)
        se_val = se.get("sentiment", 0)
        sentiment_score = normalize_score(se_val, -0.5, 0.5)
        if se.get("news_count", 0) == 0:
            sentiment_score = 50  # neutral if no news

        # Final weighted score
        final_score = (
            0.40 * ml_score +
            0.20 * arima_score +
            0.15 * risk_score +
            0.15 * industry_score +
            0.10 * sentiment_score
        )

        # Action
        if final_score >= 75: action = "STRONG_BUY"
        elif final_score >= 60: action = "BUY"
        elif final_score >= 45: action = "HOLD"
        elif final_score >= 30: action = "SELL"
        else: action = "STRONG_SELL"

        # Confidence: based on how strong the signal is
        if final_score >= 75 or final_score <= 25:
            confidence = "high"
        elif final_score >= 60 or final_score <= 40:
            confidence = "medium"
        else:
            confidence = "low"

        # Reasons
        reasons = []
        if ml_score >= 70: reasons.append("ML_bullish_" + format(ml_score, ".0f"))
        elif ml_score <= 30: reasons.append("ML_bearish_" + format(ml_score, ".0f"))
        if arima_change >= 3: reasons.append("ARIMA_up_" + format(arima_change, "+.1f") + "%")
        elif arima_change <= -3: reasons.append("ARIMA_down_" + format(arima_change, "+.1f") + "%")
        if rk.get("sharpe", 0) > 1: reasons.append("Sharpe_" + format(rk.get("sharpe", 0), ".1f"))
        if ir and ir.get("rank", 99) <= 5: reasons.append("Top_industry_rank_" + str(ir.get("rank")))
        if ir and ir.get("rank", 99) > 45: reasons.append("Bottom_industry_rank_" + str(ir.get("rank")))
        if se_val > 0.3: reasons.append("positive_sentiment")
        elif se_val < -0.3: reasons.append("negative_sentiment")

        all_scores.append({
            "symbol": sym, "close": val.get("close", ml.get("close", 0)),
            "ml_score": round(ml_score, 1),
            "arima_score": round(arima_score, 1),
            "risk_score": round(risk_score, 1),
            "industry_score": round(industry_score, 1),
            "sentiment_score": round(sentiment_score, 1),
            "final_score": round(final_score, 1),
            "action": action, "confidence": confidence,
            "reasons": reasons,
        })

    # Sort by final_score DESC, assign rank
    all_scores.sort(key=lambda x: -x["final_score"])
    for i, s in enumerate(all_scores, 1):
        s["rank"] = i

    # 9. Insert
    P("\n[9] Insert into final_signals")
    ts_now = datetime.now().isoformat()
    today = TS[:8]
    INS = """INSERT INTO final_signals
        (run_date, symbol, instrument_id, close_price,
         ml_score, arima_score, risk_score, industry_score, sentiment_score,
         final_score, action, confidence, rank, reasons_json, calculated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"""
    saved = 0
    for s in all_scores:
        try:
            cur.execute(INS, (today, s["symbol"], None, s["close"],
                s["ml_score"], s["arima_score"], s["risk_score"],
                s["industry_score"], s["sentiment_score"],
                s["final_score"], s["action"], s["confidence"],
                s["rank"], json.dumps(s["reasons"], ensure_ascii=False), ts_now))
            saved += 1
        except Exception as e:
            if saved < 3: P("  err: " + str(e)[:80])
    con.commit()
    P("  saved: " + str(saved))

    # 10. Report
    P("\n" + "=" * 60)
    P("STAGE 19 FINAL — SIGNAL COMBINATION")
    P("=" * 60)

    P("\n  Action distribution:")
    for r in cur.execute("SELECT action, COUNT(*) FROM final_signals GROUP BY action ORDER BY 2 DESC"):
        P("    " + str(r[0]).ljust(15) + " " + str(r[1]).rjust(5))

    P("\n  Confidence distribution:")
    for r in cur.execute("SELECT confidence, COUNT(*) FROM final_signals GROUP BY confidence ORDER BY 2 DESC"):
        P("    " + str(r[0]).ljust(10) + " " + str(r[1]).rjust(5))

    P("\n  Top 20 STRONG_BUY:")
    for r in cur.execute("""SELECT rank, symbol, close_price, final_score, ml_score, arima_score, risk_score, industry_score
        FROM final_signals WHERE action='STRONG_BUY'
        ORDER BY final_score DESC LIMIT 20"""):
        P("    #" + str(r["rank"]).rjust(3) + "  " + str(r["symbol"]).ljust(14) +
          "  score=" + format(r["final_score"], ".1f") +
          "  ML=" + format(r["ml_score"], ".0f") +
          " ARIMA=" + format(r["arima_score"], ".0f") +
          " Risk=" + format(r["risk_score"], ".0f") +
          " Ind=" + format(r["industry_score"], ".0f") +
          "  " + format(r["close_price"], ".0f"))

    P("\n  Top 20 BUY (60-75):")
    for r in cur.execute("""SELECT rank, symbol, close_price, final_score, ml_score, arima_score
        FROM final_signals WHERE action='BUY'
        ORDER BY final_score DESC LIMIT 20"""):
        P("    #" + str(r["rank"]).rjust(3) + "  " + str(r["symbol"]).ljust(14) +
          "  score=" + format(r["final_score"], ".1f") +
          "  ML=" + format(r["ml_score"], ".0f") +
          " ARIMA=" + format(r["arima_score"], ".0f"))

    P("\n  Top 20 STRONG_SELL:")
    for r in cur.execute("""SELECT rank, symbol, close_price, final_score, ml_score, arima_score
        FROM final_signals WHERE action='STRONG_SELL'
        ORDER BY final_score ASC LIMIT 20"""):
        P("    #" + str(r["rank"]).rjust(3) + "  " + str(r["symbol"]).ljust(14) +
          "  score=" + format(r["final_score"], ".1f") +
          "  ML=" + format(r["ml_score"], ".0f") +
          " ARIMA=" + format(r["arima_score"], ".0f"))

    # 11. JSON export
    P("\n[11] JSON export")
    jdir = OUT / "dashboards"
    jdir.mkdir(exist_ok=True)
    for sql, fn in [
        ("SELECT * FROM final_signals ORDER BY final_score DESC LIMIT 50", "01_top50_buy.json"),
        ("SELECT * FROM final_signals WHERE action='STRONG_BUY' ORDER BY final_score DESC", "02_strong_buy.json"),
        ("SELECT * FROM final_signals WHERE action='BUY' ORDER BY final_score DESC", "03_buy.json"),
        ("SELECT * FROM final_signals WHERE action IN ('SELL','STRONG_SELL') ORDER BY final_score ASC", "04_sell.json"),
        ("SELECT * FROM final_signals ORDER BY rank", "05_all_ranked.json"),
    ]:
        rows = [dict(r) for r in cur.execute(sql).fetchall()]
        (jdir / fn).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
    P("  JSON: " + str(jdir))

    P("\n" + "=" * 60)
    P("FINAL SUMMARY")
    P("=" * 60)
    P("  total signals:      " + str(saved))
    P("  STRONG_BUY:         " + str(cur.execute("SELECT COUNT(*) FROM final_signals WHERE action='STRONG_BUY'").fetchone()[0]))
    P("  BUY:                " + str(cur.execute("SELECT COUNT(*) FROM final_signals WHERE action='BUY'").fetchone()[0]))
    P("  HOLD:               " + str(cur.execute("SELECT COUNT(*) FROM final_signals WHERE action='HOLD'").fetchone()[0]))
    P("  SELL:               " + str(cur.execute("SELECT COUNT(*) FROM final_signals WHERE action='SELL'").fetchone()[0]))
    P("  STRONG_SELL:        " + str(cur.execute("SELECT COUNT(*) FROM final_signals WHERE action='STRONG_SELL'").fetchone()[0]))
    P("  elapsed:            " + str(int(time.time()-t0)) + "s")

    con.close()
    P("\n✅ STAGE 19 FINAL SIGNALS COMPLETE")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
