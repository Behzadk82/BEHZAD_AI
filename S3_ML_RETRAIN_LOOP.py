#!/usr/bin/env python3
"""Retraining loop — runs logistic regression with feature 37, saves results to ml_model_runs"""
import sqlite3, json, sys, time, pickle, hashlib
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/ml_retrain")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)

def auc_score(y_true, y_score):
    y_true = np.asarray(y_true, dtype=float); y_score = np.asarray(y_score, dtype=float)
    n_pos = y_true.sum(); n_neg = len(y_true) - n_pos
    if n_pos == 0 or n_neg == 0: return 0.5
    order = np.argsort(y_score)
    ranks = np.empty(len(y_score)); ranks[order] = np.arange(1, len(y_score)+1)
    return float((ranks[y_true==1].sum() - n_pos*(n_pos+1)/2) / (n_pos*n_neg))

def main():
    t0 = time.time()
    P("="*60)
    P("ML RETRAIN LOOP — " + TS)
    P("="*60)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # Ensure ml_model_runs table
    cur.execute("""CREATE TABLE IF NOT EXISTS ml_model_runs (
        run_id TEXT PRIMARY KEY, trained_at TEXT,
        n_stocks INTEGER, n_samples_train INTEGER, n_samples_test INTEGER,
        n_features INTEGER, accuracy REAL, precision_ REAL, recall_ REAL,
        auc REAL, target_return REAL, target_horizon INTEGER, model_blob BLOB)""")

    # Load stocks
    stocks = cur.execute("""SELECT symbol, instrument_id FROM risk_metrics_snapshots
        WHERE sharpe > 0 ORDER BY sortino DESC""").fetchall()
    P(f"  stocks: {len(stocks)}")
    if len(stocks) < 20: return 1

    # Load indicator keys
    keys = [r[0] for r in cur.execute("SELECT DISTINCT calculation_key FROM indicator_calculation_runs WHERE calculation_key NOT LIKE 'TA_%'").fetchall()]
    P(f"  indicators available: {len(keys)}")

    # Load 130-day history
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
             " SELECT instrument_id, source_date_raw, close_price FROM ranked WHERE rn <= 130"
             " ORDER BY instrument_id, source_date_raw")
        for r in cur.execute(q, chunk):
            hist.setdefault(r["instrument_id"], []).append((str(r["source_date_raw"]), float(r["close_price"] or 0)))
        if (bi // 100 + 1) % 4 == 0:
            P(f"  loaded {min(bi+100, len(ids))}/{len(ids)} ({int(time.time()-t0)}s)")
    P(f"  loaded: {len(hist)} stocks")

    # Load indicators
    P("  loading indicators...")
    ind_by_sym = defaultdict(dict)
    top_keys = keys[:40]
    ph = ",".join(["?"] * len(top_keys))
    for r in cur.execute("SELECT symbol, calculation_key, result_json FROM indicator_calculation_runs WHERE calculation_key IN (" + ph + ")", top_keys):
        try:
            arr = json.loads(r["result_json"])
            ind_by_sym[r["symbol"]][r["calculation_key"]] = {str(x["date"]): float(x["value"]) for x in arr if "value" in x}
        except: pass
    P(f"  symbols: {len(ind_by_sym)}")

    extra_keys = ["ADX_14_1d","DI_PLUS_14_1d","DI_MINUS_14_1d","AROON_OSC_25_1d",
                  "MFI_14_1d","CMF_20_1d","OBV_1d","CHOPPINESS_14_1d",
                  "BB_WIDTH_20_1d","HIST_VOL_20_1d","ULCER_14_1d",
                  "CCI_20_1d","WILLIAMS_R_14_1d","ROC_12_1d","MOMENTUM_10_1d",
                  "AWESOME_OSC_1d","PPO_12_26_1d","TRIX_15_1d","STOCH_RSI_14_1d",
                  "NATR_14_1d"]

    # Build features
    X_rows, y_rows = [], []
    for iid, rows in hist.items():
        if len(rows) < 65: continue
        sym = sym_map[iid]
        ind = ind_by_sym.get(sym, {})
        dates = [r[0] for r in rows]
        closes = np.array([r[1] for r in rows])
        for i in range(60, len(rows) - 5):
            c = closes[i]
            if c <= 10: continue
            d = dates[i]
            r1 = (c-closes[i-1])/closes[i-1] if closes[i-1]>0 else 0
            r5 = (c-closes[i-5])/closes[i-5] if closes[i-5]>0 else 0
            r10 = (c-closes[i-10])/closes[i-10] if closes[i-10]>0 else 0
            r20 = (c-closes[i-20])/closes[i-20] if closes[i-20]>0 else 0
            r60 = (c-closes[i-60])/closes[i-60] if closes[i-60]>0 else 0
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
            h52 = max(closes[i-251:i+1]) if i>=250 else max(closes[:i+1])
            l52 = min(closes[i-251:i+1]) if i>=250 else min(closes[:i+1])
            pos52 = ((c-l52)/(h52-l52)-0.5) if (h52-l52)>0 else 0
            feats = [r1, r5, r10, r20, r60, vol20, sma20_r, sma50_r,
                     (rsi_v/100) if rsi_v else 0.5,
                     macd_d/c if c>0 else 0, atr_p, bb_p, 0.0, pos52]
            for k in extra_keys:
                v = ind.get(k, {}).get(d)
                feats.append(float(v) if v is not None else 0.0)
            if not all(np.isfinite(f) for f in feats): continue
            fut = (closes[i+5] - c) / c
            label = 1 if fut > 0.05 else 0
            X_rows.append(feats); y_rows.append(label)

    if len(X_rows) < 1000:
        P(f"  insufficient samples: {len(X_rows)}"); return 1

    X = np.array(X_rows); y = np.array(y_rows)
    n_features = X.shape[1]
    P(f"  X: {X.shape}  positive: {int(y.sum())}/{len(y)} ({y.mean()*100:.1f}%)")

    # Time-based split (assume sorted by collection)
    split = int(len(X) * 0.7)
    X_tr, X_te = X[:split], X[split:]
    y_tr, y_te = y[:split], y[split:]

    # Standardize
    X_mean = X_tr.mean(axis=0); X_std = X_tr.std(axis=0) + 1e-8
    X_tr_s = (X_tr - X_mean) / X_std
    X_te_s = (X_te - X_mean) / X_std

    # Train logistic (Adam)
    P("\n  training...")
    n_pos = (y_tr==1).sum(); n_neg = len(y_tr) - n_pos
    wp = len(y_tr)/(2.0*n_pos) if n_pos>0 else 1.0
    wn = len(y_tr)/(2.0*n_neg) if n_neg>0 else 1.0
    sw = np.where(y_tr==1, wp, wn); sw /= sw.mean()

    w = np.zeros(n_features); b = 0.0
    mw = np.zeros(n_features); vw = np.zeros(n_features)
    mb = 0.0; vb = 0.0
    lr = 0.01
    for t in range(1, 501):
        z = X_tr_s @ w + b
        p = 1/(1 + np.exp(-np.clip(z, -30, 30)))
        err = (p - y_tr) * sw
        gw = (X_tr_s.T @ err)/len(y_tr) + 1e-3 * w
        gb = float(err.mean())
        mw = 0.9*mw + 0.1*gw; vw = 0.999*vw + 0.001*gw**2
        mb = 0.9*mb + 0.1*gb; vb = 0.999*vb + 0.001*gb**2
        mwh = mw/(1-0.9**t); vwh = vw/(1-0.999**t)
        mbh = mb/(1-0.9**t); vbh = vb/(1-0.999**t)
        w -= lr * mwh/(np.sqrt(vwh)+1e-8)
        b -= lr * mbh/(np.sqrt(vbh)+1e-8)

    # Eval
    p_te = 1/(1 + np.exp(-np.clip(X_te_s @ w + b, -30, 30)))
    auc = auc_score(y_te, p_te)
    pred = (p_te >= 0.5).astype(int)
    acc_ = float((y_te == pred).mean())
    tp = int(((y_te==1)&(pred==1)).sum()); fp = int(((y_te==0)&(pred==1)).sum())
    fn = int(((y_te==1)&(pred==0)).sum())
    prec_ = tp/(tp+fp) if (tp+fp)>0 else 0
    rec_ = tp/(tp+fn) if (tp+fn)>0 else 0

    P(f"\n  AUC: {auc:.3f}  acc: {acc_:.3f}  prec: {prec_:.3f}  rec: {rec_:.3f}")

    # Save to ml_model_runs
    run_id = "retrain_" + TS
    blob = pickle.dumps({"w": w, "b": b, "mean": X_mean, "std": X_std,
                        "n_features": n_features, "auc": auc})
    cur.execute("""INSERT OR REPLACE INTO ml_model_runs
        (run_id, trained_at, n_stocks, n_samples_train, n_samples_test,
         n_features, accuracy, precision_, recall_, auc, target_return,
         target_horizon, model_blob)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (run_id, datetime.now().isoformat(), len(stocks), len(X_tr), len(X_te),
         n_features, round(acc_, 4), round(prec_, 4), round(rec_, 4), round(auc, 4),
         0.05, 5, blob))
    con.commit()
    P(f"\n  saved to ml_model_runs: {run_id}")

    P("\n" + "="*60)
    P("FINAL SUMMARY")
    P("="*60)
    P(f"  samples: {len(X)}")
    P(f"  features: {n_features}")
    P(f"  AUC: {auc:.3f}")
    P(f"  run_id: {run_id}")
    P(f"  elapsed: {int(time.time()-t0)}s")

    con.close()
    P("\n✅ ML RETRAIN LOOP COMPLETE")

if __name__ == "__main__":
    try: main()
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
