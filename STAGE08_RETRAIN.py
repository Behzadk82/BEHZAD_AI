#!/usr/bin/env python3
"""Stage 08 retrain — با همه اندیکاتورهای موجود"""
import sqlite3, json, time, sys, pickle
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/stage08_retrain")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
TARGET = 0.05
FORWARD = 5

def P(s=""): print(s, flush=True)

def auc_score(y_true, y_score):
    y_true = np.asarray(y_true, dtype=float)
    y_score = np.asarray(y_score, dtype=float)
    n_pos = y_true.sum(); n_neg = len(y_true) - n_pos
    if n_pos == 0 or n_neg == 0: return 0.5
    order = np.argsort(y_score)
    ranks = np.empty(len(y_score)); ranks[order] = np.arange(1, len(y_score) + 1)
    return float((ranks[y_true == 1].sum() - n_pos*(n_pos+1)/2) / (n_pos*n_neg))

def prec(y, p):
    tp = ((y==1)&(p==1)).sum(); fp = ((y==0)&(p==1)).sum()
    return float(tp/(tp+fp)) if (tp+fp) > 0 else 0.0

def rec(y, p):
    tp = ((y==1)&(p==1)).sum(); fn = ((y==1)&(p==0)).sum()
    return float(tp/(tp+fn)) if (tp+fn) > 0 else 0.0

def acc(y, p): return float((y==p).mean())

class LogReg:
    def __init__(self, lr=0.01, epochs=400, l2=1e-3):
        self.lr = lr; self.epochs = epochs; self.l2 = l2
    def fit(self, X, y):
        n, d = X.shape
        n_pos = (y==1).sum(); n_neg = n - n_pos
        wp = n/(2.0*n_pos) if n_pos>0 else 1.0
        wn = n/(2.0*n_neg) if n_neg>0 else 1.0
        sw = np.where(y==1, wp, wn); sw /= sw.mean()
        w = np.zeros(d); b = 0.0
        mw = np.zeros(d); vw = np.zeros(d); mb = 0.0; vb = 0.0
        for t in range(1, self.epochs + 1):
            z = X @ w + b
            p = 1/(1 + np.exp(-np.clip(z, -30, 30)))
            err = (p - y) * sw
            gw = (X.T @ err)/n + self.l2 * w
            gb = float(err.mean())
            mw = 0.9*mw + 0.1*gw; vw = 0.999*vw + 0.001*gw**2
            mb = 0.9*mb + 0.1*gb; vb = 0.999*vb + 0.001*gb**2
            mwh = mw/(1-0.9**t); vwh = vw/(1-0.999**t)
            mbh = mb/(1-0.9**t); vbh = vb/(1-0.999**t)
            w -= self.lr * mwh/(np.sqrt(vwh)+1e-8)
            b -= self.lr * mbh/(np.sqrt(vbh)+1e-8)
        self.w = w; self.b = b; return self
    def predict_proba(self, X):
        z = X @ self.w + self.b
        return 1/(1 + np.exp(-np.clip(z, -30, 30)))
    def predict(self, X):
        return (self.predict_proba(X) >= 0.5).astype(int)


def main():
    t0 = time.time()
    P("=" * 60)
    P("STAGE 08 RETRAIN — " + TS)
    P("=" * 60)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # 1. Load stocks
    P("\n[1] Load stocks (from risk_metrics_snapshots — 607 with full history)")
    stocks = cur.execute("""
        SELECT symbol, instrument_id FROM risk_metrics_snapshots
        WHERE sharpe > 0 ORDER BY sortino DESC
    """).fetchall()
    P("  stocks: " + str(len(stocks)))
    if len(stocks) < 20:
        P("  insufficient"); return 1

    ids = [s["instrument_id"] for s in stocks]
    sym_map = {s["instrument_id"]: s["symbol"] for s in stocks}

    # 2. Load ALL indicator keys available
    P("\n[2] Available indicators")
    keys = [r[0] for r in cur.execute("SELECT DISTINCT calculation_key FROM indicator_calculation_runs WHERE calculation_key NOT LIKE 'TA_%'").fetchall()]
    P("  total indicator keys: " + str(len(keys)))
    # Keep only usable (with recent data)
    P("  sample: " + ", ".join(keys[:15]))

    # 3. Load 130-day close prices
    P("\n[3] Load 130-day history")
    hist = {}
    for bi in range(0, len(ids), 100):
        chunk = ids[bi:bi+100]
        iph = ",".join(["?"] * len(chunk))
        q = ("WITH ranked AS ("
             "SELECT instrument_id, source_date_raw, close_price, volume, "
             "ROW_NUMBER() OVER (PARTITION BY instrument_id ORDER BY source_date_raw DESC) as rn "
             "FROM market_history_records WHERE instrument_id IN (" + iph + ") AND volume > 0)"
             " SELECT instrument_id, source_date_raw, close_price, volume FROM ranked WHERE rn <= 130"
             " ORDER BY instrument_id, source_date_raw")
        for r in cur.execute(q, chunk):
            hist.setdefault(r["instrument_id"], []).append((str(r["source_date_raw"]), float(r["close_price"] or 0)))
        if (bi // 100 + 1) % 3 == 0:
            P("  " + str(min(bi+100, len(ids))) + "/" + str(len(ids)) + " (" + str(int(time.time()-t0)) + "s)")
    P("  loaded: " + str(len(hist)))

    # 4. Load indicators per symbol
    P("\n[4] Load indicators (last 130 days each)")
    ind_by_sym = defaultdict(dict)
    ph = ",".join(["?"] * len(keys))
    # Only load 20 most important indicators to keep speed
    top_keys = keys[:40]  # limit to 40 for speed
    ph = ",".join(["?"] * len(top_keys))
    for r in cur.execute("SELECT symbol, calculation_key, result_json FROM indicator_calculation_runs WHERE calculation_key IN (" + ph + ")", top_keys):
        try:
            arr = json.loads(r["result_json"])
            ind_by_sym[r["symbol"]][r["calculation_key"]] = {str(x["date"]): float(x["value"]) for x in arr if "value" in x}
        except: pass
    P("  symbols with indicators: " + str(len(ind_by_sym)))

    # 5. Build feature matrix — ALL features
    P("\n[5] Build features")
    # Core features
    core_cols = ["ret_1d","ret_5d","ret_10d","ret_20d","ret_60d","vol_20",
                 "sma20_r","sma50_r","rsi_norm","macd_norm","atr_pct",
                 "bb_pos","vol_ratio","pos_52w"]
    # Additional indicators from DB
    extra_keys = ["ADX_14_1d","DI_PLUS_14_1d","DI_MINUS_14_1d","AROON_OSC_25_1d",
                  "MFI_14_1d","CMF_20_1d","OBV_1d","CHOPPINESS_14_1d",
                  "BB_WIDTH_20_1d","HIST_VOL_20_1d","ULCER_14_1d",
                  "CCI_20_1d","WILLIAMS_R_14_1d","ROC_12_1d","MOMENTUM_10_1d",
                  "AWESOME_OSC_1d","PPO_12_26_1d","TRIX_15_1d","STOCH_RSI_14_1d",
                  "NATR_14_1d","DI_PLUS_14_1d","DI_MINUS_14_1d","ADX_14_1d"]

    X_rows, y_rows = [], []
    for iid, rows in hist.items():
        if len(rows) < 60 + FORWARD: continue
        sym = sym_map.get(iid, "")
        ind = ind_by_sym.get(sym, {})
        dates = [r[0] for r in rows]
        closes = np.array([r[1] for r in rows])
        vols = np.array([float(r[0] if False else 0) for r in rows])  # skip volume for now
        for i in range(60, len(rows) - FORWARD):
            c = closes[i]
            if c <= 10: continue
            d = dates[i]
            r1 = (c - closes[i-1])/closes[i-1] if closes[i-1]>0 else 0
            r5 = (c - closes[i-5])/closes[i-5] if closes[i-5]>0 else 0
            r10 = (c - closes[i-10])/closes[i-10] if closes[i-10]>0 else 0
            r20 = (c - closes[i-20])/closes[i-20] if closes[i-20]>0 else 0
            r60 = (c - closes[i-60])/closes[i-60] if closes[i-60]>0 else 0
            rets = np.diff(closes[i-20:i+1]) / np.maximum(closes[i-20:i], 1e-9)
            rets = rets[np.isfinite(rets) & (np.abs(rets)<0.5)]
            vol20 = float(rets.std()) if len(rets)>5 else 0

            sma20 = ind.get("SMA_20_1d", {})
            sma50 = ind.get("SMA_50_1d", {})
            rsi = ind.get("RSI_14_1d", {})
            ml = ind.get("MACD_line_12_26_9_1d", {}).get(d)
            ms = ind.get("MACD_signal_12_26_9_1d", {}).get(d)
            atr = ind.get("ATR_14_1d", {}).get(d)
            bu = ind.get("BB_up_20_2_1d", {}).get(d)
            bl = ind.get("BB_low_20_2_1d", {}).get(d)

            s20 = sma20.get(d); s50 = sma50.get(d); rsi_v = rsi.get(d)
            sma20_r = (c/s20-1) if s20 and s20>0 else 0
            sma50_r = (c/s50-1) if s50 and s50>0 else 0
            macd_d = (ml-ms) if ml is not None and ms is not None else 0
            atr_p = (atr/c) if atr and c>0 else 0
            bb_p = ((c-bl)/(bu-bl)-0.5) if bu and bl and (bu-bl)>0 else 0
            v_avg = vols[max(0,i-20):i].mean() if i>=20 and vols.any() else 1
            v_rat = (vols[i]/v_avg - 1) if v_avg>0 else 0
            h52 = max(closes[i-251:i+1]) if i>=250 else max(closes[:i+1])
            l52 = min(closes[i-251:i+1]) if i>=250 else min(closes[:i+1])
            pos52 = ((c-l52)/(h52-l52)-0.5) if (h52-l52)>0 else 0

            feats = [r1, r5, r10, r20, r60, vol20, sma20_r, sma50_r,
                     (rsi_v/100) if rsi_v else 0.5,
                     macd_d/c if c>0 else 0, atr_p, bb_p, v_rat, pos52]
            # Add extra indicators
            for k in extra_keys:
                v = ind.get(k, {}).get(d)
                if v is None: v = 0.0
                feats.append(float(v))
            if not all(np.isfinite(f) for f in feats): continue
            fut = (closes[i + FORWARD] - c) / c
            label = 1 if fut > TARGET else 0
            X_rows.append(feats); y_rows.append(label)

    X = np.array(X_rows); y = np.array(y_rows)
    n_features = X.shape[1]
    P("  X shape: " + str(X.shape) + "  positive: " + str(int(y.sum())) + "/" + str(len(y)) + " (" + format(y.mean()*100, ".1f") + "%)")

    if len(X) < 500:
        P("  insufficient"); return 1

    # 6. Train/test split
    P("\n[6] Split")
    split = int(len(X) * 0.7)
    X_tr, X_te = X[:split], X[split:]
    y_tr, y_te = y[:split], y[split:]
    P("  train: " + str(len(X_tr)) + "  test: " + str(len(X_te)))
    P("  train pos: " + format(y_tr.mean()*100, ".1f") + "%  test pos: " + format(y_te.mean()*100, ".1f") + "%")

    X_mean = X_tr.mean(axis=0); X_std = X_tr.std(axis=0) + 1e-8
    X_tr_s = (X_tr - X_mean) / X_std
    X_te_s = (X_te - X_mean) / X_std

    # 7. Train
    P("\n[7] Train LogisticRegression with " + str(n_features) + " features")
    lr = LogReg(lr=0.01, epochs=500, l2=1e-3)
    lr.fit(X_tr_s, y_tr)
    p_te = lr.predict_proba(X_te_s)
    pred_te = (p_te >= 0.5).astype(int)
    auc = auc_score(y_te, p_te)
    P("  AUC: " + format(auc, ".3f"))
    P("  acc: " + format(acc(y_te, pred_te), ".3f"))
    P("  prec: " + format(prec(y_te, pred_te), ".3f"))
    P("  rec: " + format(rec(y_te, pred_te), ".3f"))

    # 8. Predict latest
    P("\n[8] Predict latest")
    latest_X, latest_meta = [], []
    for iid, rows in hist.items():
        if len(rows) < 60: continue
        sym = sym_map.get(iid, "")
        ind = ind_by_sym.get(sym, {})
        dates = [r[0] for r in rows]
        closes = np.array([r[1] for r in rows])
        i = len(rows) - 1
        c = closes[i]
        if c <= 10: continue
        d = dates[i]
        r1 = (c - closes[i-1])/closes[i-1] if closes[i-1]>0 else 0
        r5 = (c - closes[i-5])/closes[i-5] if closes[i-5]>0 else 0
        r10 = (c - closes[i-10])/closes[i-10] if closes[i-10]>0 else 0
        r20 = (c - closes[i-20])/closes[i-20] if closes[i-20]>0 else 0
        r60 = (c - closes[i-60])/closes[i-60] if closes[i-60]>0 else 0
        rets = np.diff(closes[i-20:i+1]) / np.maximum(closes[i-20:i], 1e-9)
        rets = rets[np.isfinite(rets) & (np.abs(rets)<0.5)]
        vol20 = float(rets.std()) if len(rets)>5 else 0
        sma20 = ind.get("SMA_20_1d", {}); sma50 = ind.get("SMA_50_1d", {})
        rsi = ind.get("RSI_14_1d", {})
        ml = ind.get("MACD_line_12_26_9_1d", {}).get(d)
        ms = ind.get("MACD_signal_12_26_9_1d", {}).get(d)
        atr = ind.get("ATR_14_1d", {}).get(d)
        bu = ind.get("BB_up_20_2_1d", {}).get(d)
        bl = ind.get("BB_low_20_2_1d", {}).get(d)
        s20 = sma20.get(d); s50 = sma50.get(d); rsi_v = rsi.get(d)
        sma20_r = (c/s20-1) if s20 and s20>0 else 0
        sma50_r = (c/s50-1) if s50 and s50>0 else 0
        macd_d = (ml-ms) if ml is not None and ms is not None else 0
        atr_p = (atr/c) if atr and c>0 else 0
        bb_p = ((c-bl)/(bu-bl)-0.5) if bu and bl and (bu-bl)>0 else 0
        h52 = max(closes[i-251:i+1]) if i>=250 else max(closes)
        l52 = min(closes[i-251:i+1]) if i>=250 else min(closes)
        pos52 = ((c-l52)/(h52-l52)-0.5) if (h52-l52)>0 else 0
        feats = [r1, r5, r10, r20, r60, vol20, sma20_r, sma50_r,
                 (rsi_v/100) if rsi_v else 0.5,
                 macd_d/c if c>0 else 0, atr_p, bb_p, 0, pos52]
        for k in extra_keys:
            v = ind.get(k, {}).get(d)
            if v is None: v = 0.0
            feats.append(float(v))
        if not all(np.isfinite(f) for f in feats): continue
        latest_X.append(feats); latest_meta.append((iid, sym, d, c))

    if not latest_X:
        P("  no predictions"); return 1

    latest_X_s = (np.array(latest_X) - X_mean) / X_std
    p_lat = lr.predict_proba(latest_X_s)

    # 9. Save predictions
    P("\n[9] Save predictions")
    # Ensure schema is right (from Stage 10 fix)
    cur.execute("DELETE FROM ml_stock_predictions WHERE run_id LIKE 'stage08_retrain_%'")
    run_id = "stage08_retrain_" + TS
    ts_now = datetime.now().isoformat()
    saved = 0
    for i, (iid, sym, d, close) in enumerate(latest_meta):
        prob = float(p_lat[i]); score = prob * 100
        action = "BUY" if prob >= 0.6 else "WATCH" if prob >= 0.45 else "NEUTRAL" if prob >= 0.3 else "AVOID"
        conf = "high" if abs(prob - 0.5) > 0.2 else "medium" if abs(prob - 0.5) > 0.1 else "low"
        try:
            cur.execute("""INSERT INTO ml_stock_predictions
                (run_id, symbol, instrument_id, prediction_date, model_version,
                 predicted_prob, prediction_score, action_signal, confidence_bin,
                 close_price, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (run_id, sym, iid, d, "logreg_v2_" + str(n_features) + "f",
                 prob, score, action, conf, close, ts_now))
            saved += 1
        except Exception as e:
            if saved < 3: P("  err: " + str(e)[:80])
    con.commit()
    P("  saved: " + str(saved))

    # 10. Top 20 BUY
    P("\n[10] Top 20 BUY candidates")
    for r in cur.execute("""SELECT symbol, prediction_score, close_price, confidence_bin
        FROM ml_stock_predictions WHERE run_id = ? AND action_signal='BUY'
        ORDER BY prediction_score DESC LIMIT 20""", (run_id,)):
        P("  " + str(r["symbol"]).ljust(14) + " score=" + format(r["prediction_score"], ".1f") + "  close=" + format(r["close_price"], ".0f") + "  " + str(r["confidence_bin"]))

    # 11. Top 20 AVOID (SELL candidates)
    P("\n[11] Top 20 AVOID candidates")
    for r in cur.execute("""SELECT symbol, prediction_score, close_price
        FROM ml_stock_predictions WHERE run_id = ? AND action_signal='AVOID'
        ORDER BY prediction_score ASC LIMIT 20""", (run_id,)):
        P("  " + str(r["symbol"]).ljust(14) + " score=" + format(r["prediction_score"], ".1f") + "  close=" + format(r["close_price"], ".0f"))

    # 12. Final
    P("\n" + "=" * 60)
    P("FINAL SUMMARY")
    P("=" * 60)
    P("  features used:      " + str(n_features))
    P("  samples:            " + str(len(X)))
    P("  AUC:                " + format(auc, ".3f"))
    P("  accuracy:           " + format(acc(y_te, pred_te), ".3f"))
    P("  predictions saved:  " + str(saved))
    P("  BUY count:          " + str(cur.execute("SELECT COUNT(*) FROM ml_stock_predictions WHERE run_id=? AND action_signal='BUY'", (run_id,)).fetchone()[0]))
    P("  AVOID count:        " + str(cur.execute("SELECT COUNT(*) FROM ml_stock_predictions WHERE run_id=? AND action_signal='AVOID'", (run_id,)).fetchone()[0]))
    P("  elapsed:            " + str(int(time.time()-t0)) + "s")

    # Save models
    with open(OUT / ("logreg_" + TS + ".pkl"), "wb") as f:
        pickle.dump({"model": {"w": lr.w, "b": lr.b},
                     "scaler": {"mean": X_mean, "std": X_std},
                     "auc": auc}, f)

    con.close()
    P("\n✅ STAGE 08 RETRAIN COMPLETE")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
