#!/usr/bin/env python3
"""STAGE 07 — QUANTITATIVE MODELS: ARIMA(1,1,0) + GARCH/EWMA + VAR(1)"""
import sqlite3, json, sys, time
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)


# ═══ ARIMA(1,1,0) — simple point forecast ═══
def arima_110(closes, horizon=5):
    """Fit ARIMA(1,1,0): y_t = phi * y_{t-1} + eps, where y = diff(x)"""
    x = np.asarray(closes, dtype=float)
    if len(x) < 50 or np.any(x <= 0):
        return None
    y = np.diff(x)
    if len(y) < 30:
        return None
    # Fit phi via OLS: y_t = phi * y_{t-1}
    y_lag = y[:-1]
    y_cur = y[1:]
    denom = float(np.dot(y_lag, y_lag))
    if denom <= 1e-12:
        return None
    phi = float(np.dot(y_lag, y_cur) / denom)
    phi = max(-0.99, min(0.99, phi))  # stability
    # Residuals
    residuals = y_cur - phi * y_lag
    sigma = float(np.std(residuals))
    # Forecast
    last_x = float(x[-1])
    last_y = float(y[-1])
    forecasts = []
    y_hat = last_y
    for h in range(1, horizon + 1):
        y_hat = phi * y_hat
        x_hat = last_x + sum(phi ** k * last_y for k in range(1, h + 1))
        forecasts.append(x_hat)
    return {
        "phi": round(phi, 4),
        "sigma": round(sigma, 6),
        "last_price": round(last_x, 2),
        "forecast_1d": round(forecasts[0], 2) if forecasts else None,
        "forecast_5d": round(forecasts[-1], 2) if forecasts else None,
        "change_5d_pct": round((forecasts[-1] - last_x) / last_x * 100, 3) if last_x > 0 and forecasts else None,
        "ci_95_5d_low": round(forecasts[-1] - 1.96 * sigma * np.sqrt(5), 2) if forecasts else None,
        "ci_95_5d_high": round(forecasts[-1] + 1.96 * sigma * np.sqrt(5), 2) if forecasts else None,
    }


# ═══ GARCH/EWMA — volatility forecast ═══
def ewma_vol(closes, lam=0.94, horizon=22):
    """RiskMetrics-style EWMA volatility (IGARCH(1,1) with alpha=1-lam, beta=lam)"""
    x = np.asarray(closes, dtype=float)
    if len(x) < 50:
        return None
    rets = np.diff(x) / x[:-1]
    rets = rets[np.isfinite(rets) & (np.abs(rets) < 0.5)]
    if len(rets) < 30:
        return None
    # Initialize with variance of first 20 returns
    v = float(np.var(rets[:20]))
    for r in rets[20:]:
        v = lam * v + (1 - lam) * r * r
    sigma_d = float(np.sqrt(v))
    sigma_a = sigma_d * np.sqrt(252)
    # Long-run variance (sample)
    lr_var = float(np.var(rets))
    # Multi-step forecast: mean reversion to LR
    # sigma^2_{t+h} = lr_var + (v - lr_var) * lam^h
    forecasts = []
    for h in range(1, horizon + 1):
        vh = lr_var + (v - lr_var) * (lam ** h)
        forecasts.append(np.sqrt(vh) * np.sqrt(252) * 100)
    return {
        "lam": lam,
        "n_returns": len(rets),
        "daily_vol_pct": round(sigma_d * 100, 3),
        "ann_vol_pct": round(sigma_a * 100, 2),
        "long_run_ann_vol_pct": round(np.sqrt(lr_var) * np.sqrt(252) * 100, 2),
        "forecast_1d_ann_vol_pct": round(forecasts[0], 2),
        "forecast_5d_ann_vol_pct": round(forecasts[4], 2),
        "forecast_22d_ann_vol_pct": round(forecasts[-1], 2),
    }


# ═══ VAR(1) — stock vs market returns ═══
def var_1(stock_rets, market_rets):
    """VAR(1): r_t = A * r_{t-1} + eps"""
    s = np.asarray(stock_rets, dtype=float)
    m = np.asarray(market_rets, dtype=float)
    n = min(len(s), len(m))
    if n < 30:
        return None
    s = s[:n]; m = m[:n]
    # Design matrix: [s_{t-1}, m_{t-1}, 1]
    X = np.column_stack([s[:-1], m[:-1], np.ones(n - 1)])
    ys = s[1:]; ym = m[1:]
    try:
        # Solve for stock equation
        beta_s = np.linalg.lstsq(X, ys, rcond=None)[0]
        # Solve for market equation
        beta_m = np.linalg.lstsq(X, ym, rcond=None)[0]
        # R² for stock
        yhat = X @ beta_s
        ss_res = float(np.sum((ys - yhat) ** 2))
        ss_tot = float(np.sum((ys - ys.mean()) ** 2))
        r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0
        # Last state
        last_s = float(s[-1]); last_m = float(m[-1])
        # 1-step forecast
        next_s = beta_s[0] * last_s + beta_s[1] * last_m + beta_s[2]
        return {
            "coef_self_lag": round(float(beta_s[0]), 4),
            "coef_market_lag": round(float(beta_s[1]), 4),
            "coef_intercept": round(float(beta_s[2]), 6),
            "r_squared": round(r2, 4),
            "next_ret_forecast_pct": round(float(next_s) * 100, 4),
            "n_obs": n,
        }
    except Exception:
        return None


def main():
    t0 = time.time()
    P("=" * 60)
    P("STAGE 07 — QUANTITATIVE MODELS")
    P("=" * 60)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # Tables
    P("\n[1] Create tables")
    cur.execute("""CREATE TABLE IF NOT EXISTS arima_forecasts (
        fc_id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT, instrument_id TEXT, calc_date TEXT,
        last_price REAL, phi REAL, sigma REAL,
        forecast_1d REAL, forecast_5d REAL, change_5d_pct REAL,
        ci_95_5d_low REAL, ci_95_5d_high REAL,
        calculated_at TEXT)""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_arima_sym ON arima_forecasts(symbol)")
    cur.execute("DELETE FROM arima_forecasts")

    cur.execute("""CREATE TABLE IF NOT EXISTS volatility_forecasts (
        vf_id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT, instrument_id TEXT, calc_date TEXT,
        lam REAL, n_returns INTEGER,
        daily_vol_pct REAL, ann_vol_pct REAL,
        long_run_ann_vol_pct REAL,
        forecast_1d_ann_vol_pct REAL,
        forecast_5d_ann_vol_pct REAL,
        forecast_22d_ann_vol_pct REAL,
        calculated_at TEXT)""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_vf_sym ON volatility_forecasts(symbol)")
    cur.execute("DELETE FROM volatility_forecasts")

    cur.execute("""CREATE TABLE IF NOT EXISTS var_forecasts (
        var_id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT, instrument_id TEXT, calc_date TEXT,
        coef_self_lag REAL, coef_market_lag REAL, coef_intercept REAL,
        r_squared REAL, next_ret_forecast_pct REAL, n_obs INTEGER,
        calculated_at TEXT)""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_var_sym ON var_forecasts(symbol)")
    cur.execute("DELETE FROM var_forecasts")
    con.commit()
    P("  arima_forecasts, volatility_forecasts, var_forecasts")

    # Stocks
    P("\n[2] Load stocks")
    stocks = cur.execute("""
        SELECT symbol, instrument_id FROM risk_metrics_snapshots
        WHERE sharpe > 0 AND instrument_id IS NOT NULL
        ORDER BY sortino DESC LIMIT 100
    """).fetchall()
    if len(stocks) < 20:
        stocks = cur.execute("""
            SELECT symbol, instrument_id FROM valuation_snapshots_v2
            WHERE market_cap > 0 AND instrument_id IS NOT NULL
            ORDER BY market_cap DESC LIMIT 100
        """).fetchall()
    P("  stocks: " + str(len(stocks)))

    # Load 250-day history
    P("\n[3] Load 250-day close prices")
    hist = {}
    market_rets_by_date = defaultdict(list)
    for bi in range(0, len(stocks), 50):
        chunk = stocks[bi:bi+50]
        ids = [s["instrument_id"] for s in chunk]
        iph = ",".join(["?"] * len(ids))
        q = ("WITH ranked AS ("
             "SELECT instrument_id, source_date_raw, close_price, "
             "ROW_NUMBER() OVER (PARTITION BY instrument_id ORDER BY source_date_raw DESC) as rn "
             "FROM market_history_records WHERE instrument_id IN (" + iph + ") AND volume > 0)"
             " SELECT instrument_id, source_date_raw, close_price FROM ranked WHERE rn <= 250"
             " ORDER BY instrument_id, source_date_raw")
        rows_by_id = defaultdict(list)
        for r in cur.execute(q, ids):
            rows_by_id[r["instrument_id"]].append((str(r["source_date_raw"]), float(r["close_price"] or 0)))
        for s in chunk:
            if s["instrument_id"] in rows_by_id:
                hist[s["instrument_id"]] = rows_by_id[s["instrument_id"]]
    P("  loaded: " + str(len(hist)))

    # Build market return series
    for iid, rows in hist.items():
        if len(rows) < 3: continue
        for i in range(1, len(rows)):
            c = rows[i][1]; pc = rows[i-1][1]
            if pc > 0 and c > 0:
                r = (c - pc) / pc
                if abs(r) < 0.5:
                    market_rets_by_date[rows[i][0]].append(r)
    market_ret_map = {d: float(np.mean(rs)) for d, rs in market_rets_by_date.items() if len(rs) >= 30}
    P("  market dates: " + str(len(market_ret_map)))

    # Compute for each stock
    P("\n[4] Compute models")
    ts_now = datetime.now().isoformat()
    today = TS[:8]
    sym_map = {s["instrument_id"]: s["symbol"] for s in stocks}

    arima_rows = []; vol_rows = []; var_rows = []
    counts = {"arima": 0, "vol": 0, "var": 0, "fail": 0}

    for idx, (iid, rows) in enumerate(hist.items()):
        if len(rows) < 100: continue
        sym = sym_map.get(iid, "")
        closes = np.array([r[1] for r in rows], dtype=float)
        if closes[-1] <= 10: continue
        dates = [r[0] for r in rows]

        # ARIMA
        try:
            ar = arima_110(closes, horizon=5)
            if ar:
                arima_rows.append((sym, iid, today,
                    ar["last_price"], ar["phi"], ar["sigma"],
                    ar["forecast_1d"], ar["forecast_5d"], ar["change_5d_pct"],
                    ar["ci_95_5d_low"], ar["ci_95_5d_high"], ts_now))
                counts["arima"] += 1
        except Exception:
            counts["fail"] += 1

        # EWMA Vol
        try:
            vf = ewma_vol(closes, lam=0.94, horizon=22)
            if vf:
                vol_rows.append((sym, iid, today,
                    vf["lam"], vf["n_returns"],
                    vf["daily_vol_pct"], vf["ann_vol_pct"],
                    vf["long_run_ann_vol_pct"],
                    vf["forecast_1d_ann_vol_pct"],
                    vf["forecast_5d_ann_vol_pct"],
                    vf["forecast_22d_ann_vol_pct"], ts_now))
                counts["vol"] += 1
        except Exception:
            counts["fail"] += 1

        # VAR (need common dates with market)
        try:
            stock_rets = []; mkt_rets = []
            for i in range(1, len(rows)):
                d = rows[i][0]
                if d not in market_ret_map: continue
                c = rows[i][1]; pc = rows[i-1][1]
                if pc > 0 and c > 0:
                    r = (c - pc) / pc
                    if abs(r) < 0.5:
                        stock_rets.append(r)
                        mkt_rets.append(market_ret_map[d])
            if len(stock_rets) >= 30:
                vr = var_1(stock_rets, mkt_rets)
                if vr:
                    var_rows.append((sym, iid, today,
                        vr["coef_self_lag"], vr["coef_market_lag"], vr["coef_intercept"],
                        vr["r_squared"], vr["next_ret_forecast_pct"], vr["n_obs"], ts_now))
                    counts["var"] += 1
        except Exception:
            pass

        if (idx + 1) % 25 == 0:
            P("  " + str(idx+1) + "/" + str(len(hist)) + " arima=" + str(counts["arima"]) +
              " vol=" + str(counts["vol"]) + " var=" + str(counts["var"]) + " (" + str(int(time.time()-t0)) + "s)")

    # Insert
    P("\n[5] Insert")
    if arima_rows:
        cur.executemany("""INSERT INTO arima_forecasts
            (symbol, instrument_id, calc_date, last_price, phi, sigma,
             forecast_1d, forecast_5d, change_5d_pct,
             ci_95_5d_low, ci_95_5d_high, calculated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", arima_rows)
    if vol_rows:
        cur.executemany("""INSERT INTO volatility_forecasts
            (symbol, instrument_id, calc_date, lam, n_returns,
             daily_vol_pct, ann_vol_pct, long_run_ann_vol_pct,
             forecast_1d_ann_vol_pct, forecast_5d_ann_vol_pct, forecast_22d_ann_vol_pct, calculated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", vol_rows)
    if var_rows:
        cur.executemany("""INSERT INTO var_forecasts
            (symbol, instrument_id, calc_date, coef_self_lag, coef_market_lag,
             coef_intercept, r_squared, next_ret_forecast_pct, n_obs, calculated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)""", var_rows)
    con.commit()
    P("  arima=" + str(len(arima_rows)) + " vol=" + str(len(vol_rows)) + " var=" + str(len(var_rows)))

    # Report
    P("\n" + "=" * 60)
    P("STAGE 07 FINAL")
    P("=" * 60)
    P("  arima_forecasts:       " + str(len(arima_rows)))
    P("  volatility_forecasts:  " + str(len(vol_rows)))
    P("  var_forecasts:         " + str(len(var_rows)))
    P("  failures:              " + str(counts["fail"]))

    if arima_rows:
        P("\n  Top 10 ARIMA bullish (5d forecast):")
        for r in cur.execute("SELECT symbol, last_price, forecast_5d, change_5d_pct, phi FROM arima_forecasts ORDER BY change_5d_pct DESC LIMIT 10"):
            P("    " + str(r["symbol"]).ljust(14) + "  " + format(r["last_price"], ".0f") +
              " → " + format(r["forecast_5d"], ".0f") +
              "  (" + format(r["change_5d_pct"], "+.2f") + "%)  phi=" + format(r["phi"], ".3f"))

        P("\n  Top 10 ARIMA bearish:")
        for r in cur.execute("SELECT symbol, last_price, forecast_5d, change_5d_pct FROM arima_forecasts ORDER BY change_5d_pct ASC LIMIT 10"):
            P("    " + str(r["symbol"]).ljust(14) + "  " + format(r["last_price"], ".0f") +
              " → " + format(r["forecast_5d"], ".0f") +
              "  (" + format(r["change_5d_pct"], "+.2f") + "%)")

    if vol_rows:
        P("\n  Top 10 upcoming volatility (5d forecast):")
        for r in cur.execute("SELECT symbol, ann_vol_pct, forecast_5d_ann_vol_pct FROM volatility_forecasts ORDER BY forecast_5d_ann_vol_pct DESC LIMIT 10"):
            P("    " + str(r["symbol"]).ljust(14) + "  current=" + format(r["ann_vol_pct"], ".1f") +
              "%  f5d=" + format(r["forecast_5d_ann_vol_pct"], ".1f") + "%")

        P("\n  Top 10 low upcoming vol:")
        for r in cur.execute("SELECT symbol, ann_vol_pct, forecast_5d_ann_vol_pct FROM volatility_forecasts ORDER BY forecast_5d_ann_vol_pct ASC LIMIT 10"):
            P("    " + str(r["symbol"]).ljust(14) + "  current=" + format(r["ann_vol_pct"], ".1f") +
              "%  f5d=" + format(r["forecast_5d_ann_vol_pct"], ".1f") + "%")

    if var_rows:
        P("\n  Top 10 VAR R² (most predictable from market):")
        for r in cur.execute("SELECT symbol, r_squared, coef_market_lag, next_ret_forecast_pct FROM var_forecasts ORDER BY r_squared DESC LIMIT 10"):
            P("    " + str(r["symbol"]).ljust(14) + "  R²=" + format(r["r_squared"], ".3f") +
              "  beta_mkt=" + format(r["coef_market_lag"], ".3f") +
              "  next=" + format(r["next_ret_forecast_pct"], "+.2f") + "%")

        P("\n  Top 10 VAR forecast bullish:")
        for r in cur.execute("SELECT symbol, next_ret_forecast_pct, r_squared FROM var_forecasts ORDER BY next_ret_forecast_pct DESC LIMIT 10"):
            P("    " + str(r["symbol"]).ljust(14) + "  next=" + format(r["next_ret_forecast_pct"], "+.2f") + "%  R²=" + format(r["r_squared"], ".3f"))

    # JSON export
    jdir = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/stage07/dashboards")
    jdir.mkdir(parents=True, exist_ok=True)
    for sql, fn in [
        ("SELECT * FROM arima_forecasts ORDER BY change_5d_pct DESC", "01_arima.json"),
        ("SELECT * FROM volatility_forecasts ORDER BY forecast_5d_ann_vol_pct DESC", "02_volatility.json"),
        ("SELECT * FROM var_forecasts ORDER BY r_squared DESC", "03_var.json"),
    ]:
        rows = [dict(r) for r in cur.execute(sql).fetchall()]
        (jdir / fn).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))

    P("\n  JSON: " + str(jdir))
    P("  elapsed: " + str(int(time.time()-t0)) + "s")

    con.close()
    P("\n✅ STAGE 07 COMPLETE")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
