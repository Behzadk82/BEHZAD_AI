#!/usr/bin/env python3
"""B17: Real ML model — logistic regression on 4.5M OHLCV"""
import sqlite3, sys, os, subprocess, json, time, pickle
import numpy as np
import pandas as pd
from collections import defaultdict
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch17")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

TARGET_RETURN = 0.03   # 3% target
TARGET_HORIZON = 5     # 5 days
MIN_DAYS = 70          # minimum history
LOOKBACK = 130         # last N days
WINSOR = 1.0           # cap returns to +/- 100%

def P(s=""): print(s, flush=True)


def compute_features(closes, highs, lows, vols):
    """Compute 20 features per date (vectorized)"""
    n = len(closes)
    if n < 60:
        return None
    closes = np.asarray(closes, dtype=float)
    highs = np.asarray(highs, dtype=float)
    lows = np.asarray(lows, dtype=float)
    vols = np.asarray(vols, dtype=float)
    
    # Use pandas for convenience
    close = pd.Series(closes)
    high = pd.Series(highs)
    low = pd.Series(lows)
    vol = pd.Series(vols)
    
    # Returns
    ret = close.pct_change()
    ret = ret.clip(-WINSOR, WINSOR)
    
    # Indicators
    sma20 = close.rolling(20).mean()
    sma50 = close.rolling(50).mean()
    sma100 = close.rolling(100).mean()
    
    # RSI
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(14).mean()
    rs = gain / (loss + 1e-12)
    rsi = 100 - 100 / (1 + rs)
    
    # MACD
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    macd_signal = macd_line.ewm(span=9, adjust=False).mean()
    macd_hist = macd_line - macd_signal
    
    # Bollinger
    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    bb_up = bb_mid + 2 * bb_std
    bb_low = bb_mid - 2 * bb_std
    bb_range = (bb_up - bb_low).replace(0, np.nan)
    bb_pos = (close - bb_low) / bb_range - 0.5
    
    # ATR
    tr = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    atr_pct = atr / close * 100
    
    # Volume ratios
    vol_ma20 = vol.rolling(20).mean()
    vol_ma5 = vol.rolling(5).mean()
    vol_ratio_5_20 = vol_ma5 / (vol_ma20 + 1e-9)
    vol_ratio_1_20 = vol / (vol_ma20 + 1e-9)
    
    # Volatility
    vol_20 = ret.rolling(20).std()
    
    # Peak/drawdown
    high_20 = high.rolling(20).max()
    low_20 = low.rolling(20).min()
    high_ratio = close / (high_20 + 1e-9)
    low_ratio = close / (low_20 + 1e-9)
    
    # Drawdown from 20-day peak
    peak_20 = close.rolling(20).max()
    dd_20 = (close - peak_20) / (peak_20 + 1e-9) * 100
    
    # Positive days
    pos_days_20 = (ret > 0).astype(float).rolling(20).mean()
    
    # Peak days ago (days since peak in last 20 days)
    peak_days_ago = np.zeros(n)
    for i in range(20, n):
        window = closes[i-19:i+1]
        peak_idx = np.argmax(window)
        peak_days_ago[i] = 19 - peak_idx
    
    # Build DataFrame
    df = pd.DataFrame({
        "ret_1d": ret,
        "ret_5d": close.pct_change(5),
        "ret_10d": close.pct_change(10),
        "ret_20d": close.pct_change(20),
        "ret_60d": close.pct_change(60),
        "rsi_14": rsi / 100,
        "macd_hist_n": macd_hist / (close + 1e-9),
        "sma20_ratio": close / (sma20 + 1e-9) - 1,
        "sma50_ratio": close / (sma50 + 1e-9) - 1,
        "sma100_ratio": close / (sma100 + 1e-9) - 1,
        "bb_position": bb_pos,
        "atr_pct": atr_pct,
        "vol_ratio_5_20": vol_ratio_5_20,
        "vol_ratio_1_20": vol_ratio_1_20,
        "volatility_20": vol_20,
        "high_20_ratio": high_ratio - 1,
        "low_20_ratio": low_ratio - 1,
        "positive_days_20": pos_days_20,
        "peak_days_ago": peak_days_ago / 20.0,
        "drawdown_20": dd_20 / 100.0,
    })
    return df


def auc(y_true, y_score):
    """Manual AUC"""
    order = np.argsort(-y_score)
    y_sorted = y_true[order]
    n_pos = y_sorted.sum()
    n_neg = len(y_sorted) - n_pos
    if n_pos == 0 or n_neg == 0:
        return 0.5
    cum_pos = 0; cum_neg = 0; auc_val = 0.0
    for y in y_sorted:
        if y == 1:
            cum_pos += 1
        else:
            cum_neg += 1
            auc_val += cum_pos
    return auc_val / (n_pos * n_neg)


def train_logistic(X, y, n_iter=800, lr=0.01, l2=1e-4):
    """Logistic regression via gradient descent"""
    n_samples, n_features = X.shape
    w = np.zeros(n_features)
    b = 0.0
    # Adam
    m_w = np.zeros(n_features); v_w = np.zeros(n_features)
    m_b = 0.0; v_b = 0.0
    beta1, beta2, eps = 0.9, 0.999, 1e-8
    for it in range(1, n_iter + 1):
        z = X @ w + b
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        # Gradients
        dw = (X.T @ (p - y)) / n_samples + l2 * w
        db = float(np.mean(p - y))
        # Adam update
        m_w = beta1 * m_w + (1 - beta1) * dw
        v_w = beta2 * v_w + (1 - beta2) * (dw ** 2)
        m_b = beta1 * m_b + (1 - beta1) * db
        v_b = beta2 * v_b + (1 - beta2) * (db ** 2)
        m_w_hat = m_w / (1 - beta1 ** it)
        v_w_hat = v_w / (1 - beta2 ** it)
        m_b_hat = m_b / (1 - beta1 ** it)
        v_b_hat = v_b / (1 - beta2 ** it)
        w -= lr * m_w_hat / (np.sqrt(v_w_hat) + eps)
        b -= lr * m_b_hat / (np.sqrt(v_b_hat) + eps)
        if it % 200 == 0:
            loss = -(np.mean(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12)))
            P(f"    iter {it}: loss={loss:.4f}")
    return w, b


def main():
    t0 = time.time()
    P(f"═══ B17 ML MODEL — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b17_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b17_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("PRAGMA cache_size=-100000")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # 1. Tables
    P("\n【۱】 Create ml tables")
    cur.execute("""CREATE TABLE IF NOT EXISTS ml_stock_predictions (
        pred_id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL, symbol TEXT, instrument_id TEXT NOT NULL,
        prediction_date TEXT NOT NULL,
        model_version TEXT, predicted_prob REAL, prediction_score REAL,
        action_signal TEXT, confidence_bin TEXT,
        reversal_flag INTEGER DEFAULT 0,
        ret_1d REAL, ret_5d REAL, ret_20d REAL, ret_60d REAL,
        drawdown_20 REAL, peak_days_ago REAL,
        features_json TEXT, created_at TEXT NOT NULL)""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_mlp_sig ON ml_stock_predictions(action_signal, prediction_date)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_mlp_sym ON ml_stock_predictions(symbol)")

    cur.execute("""CREATE TABLE IF NOT EXISTS ml_model_runs (
        run_id TEXT PRIMARY KEY, trained_at TEXT,
        n_stocks INTEGER, n_samples_train INTEGER, n_samples_test INTEGER,
        n_features INTEGER, accuracy REAL, precision_ REAL, recall_ REAL,
        auc REAL, target_return REAL, target_horizon INTEGER,
        model_blob BLOB)""")

    # clear old predictions (keep only latest run)
    cur.execute("DELETE FROM ml_stock_predictions")
    con.commit()
    P("  ✓")

    # 2. Stock list
    P("\n【۲】 Stock list (≥70 days)")
    stocks = cur.execute("""
        SELECT h.instrument_id, MAX(i.symbol) as symbol
        FROM market_history_records h
        INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
        LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
        WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
          AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
          AND h.volume > 0
        GROUP BY h.instrument_id HAVING COUNT(*) >= ?
    """, (MIN_DAYS,)).fetchall()
    stock_ids = [s["instrument_id"] for s in stocks]
    sym_map = {s["instrument_id"]: (s["symbol"] or "") for s in stocks}
    P(f"  stocks: {len(stock_ids)}")

    # 3. Load history (batched)
    P("\n【３】 Load history (last 130 days)")
    hist = defaultdict(list)
    BATCH = 100
    for bi in range(0, len(stock_ids), BATCH):
        chunk = stock_ids[bi:bi+BATCH]
        iph = ",".join(["?"] * len(chunk))
        for r in cur.execute(f"""
            SELECT instrument_id, source_date_raw as d, close_price, high_price, low_price, volume
            FROM market_history_records
            WHERE instrument_id IN ({iph}) AND volume > 0
              AND source_date_raw >= (
                  SELECT source_date_raw FROM market_history_records h2
                  WHERE h2.instrument_id = market_history_records.instrument_id AND h2.volume > 0
                  ORDER BY h2.source_date_raw DESC LIMIT 1 OFFSET {LOOKBACK-1}
              )
            ORDER BY instrument_id, source_date_raw
        """, chunk):
            hist[r["instrument_id"]].append((
                str(r["d"]), float(r["close_price"] or 0),
                float(r["high_price"] or 0), float(r["low_price"] or 0),
                float(r["volume"] or 0)))
        if (bi // BATCH + 1) % 3 == 0:
            P(f"    {min(bi+BATCH, len(stock_ids))}/{len(stock_ids)} ({time.time()-t0:.0f}s)")
    P(f"  loaded: {len(hist)} stocks")

    # 4. Feature + label building
    P("\n【４】 Build feature matrix + labels")
    all_X = []
    all_y = []
    all_dates = []
    all_syms = []
    latest_features = {}   # iid -> (date, feature_dict)
    
    stocks_processed = 0
    for iid, rows in hist.items():
        sym = sym_map.get(iid, "")
        if len(rows) < MIN_DAYS: continue
        dates = [r[0] for r in rows]
        closes = [r[1] for r in rows]
        highs = [r[2] for r in rows]
        lows = [r[3] for r in rows]
        vols = [r[4] for r in rows]
        if closes[-1] <= 10: continue
        
        try:
            df = compute_features(closes, highs, lows, vols)
        except Exception:
            continue
        if df is None: continue
        n = len(df)
        # Drop first 60 rows (features need 60 days history)
        for i in range(60, n - TARGET_HORIZON):
            if i + TARGET_HORIZON >= len(closes): break
            feat = df.iloc[i].values
            if np.any(np.isnan(feat)): continue
            cur_c = closes[i]
            fut_c = closes[i + TARGET_HORIZON]
            if cur_c <= 0: continue
            fut_ret = (fut_c - cur_c) / cur_c
            label = 1 if fut_ret > TARGET_RETURN else 0
            all_X.append(feat)
            all_y.append(label)
            all_dates.append(dates[i])
            all_syms.append(sym)
        
        # latest features (last row of df, for prediction)
        if n > 60:
            feat_last = df.iloc[-1].values
            if not np.any(np.isnan(feat_last)):
                latest_features[iid] = (dates[-1], feat_last, sym)
        
        stocks_processed += 1
        if stocks_processed % 100 == 0:
            P(f"    processed {stocks_processed} stocks, {len(all_X)} examples ({time.time()-t0:.0f}s)")
    
    if len(all_X) < 500:
        sys.exit(f"  ✗ insufficient data: {len(all_X)} examples")
    
    X_all = np.array(all_X, dtype=float)
    y_all = np.array(all_y, dtype=float)
    P(f"  X shape: {X_all.shape}")
    P(f"  y: {y_all.sum():.0f} positive / {len(y_all)} total ({y_all.mean()*100:.1f}%)")

    # 5. Train/test split (time-based)
    P("\n【５】 Train/test split (time-based 70/30)")
    order = np.argsort(all_dates)
    X_all = X_all[order]
    y_all = y_all[order]
    dates_sorted = np.array(all_dates)[order]
    
    split_idx = int(len(X_all) * 0.7)
    X_train, y_train = X_all[:split_idx], y_all[:split_idx]
    X_test, y_test = X_all[split_idx:], y_all[split_idx:]
    P(f"  train: {len(X_train)} examples (dates ≤ {dates_sorted[split_idx-1]})")
    P(f"  test:  {len(X_test)} examples (dates ≥ {dates_sorted[split_idx]})")
    P(f"  train pos rate: {y_train.mean()*100:.2f}%")
    P(f"  test pos rate:  {y_test.mean()*100:.2f}%")

    # 6. Standardize
    P("\n【６】 Standardize")
    X_mean = X_train.mean(axis=0)
    X_std = X_train.std(axis=0) + 1e-8
    X_train_n = (X_train - X_mean) / X_std
    X_test_n = (X_test - X_mean) / X_std

    # 7. Train
    P("\n【７】 Train logistic regression")
    w, b = train_logistic(X_train_n, y_train, n_iter=800, lr=0.01, l2=1e-4)
    P(f"  weights: {np.round(w, 3).tolist()}")

    # 8. Evaluate
    P("\n【８】 Evaluation on test set")
    z_test = X_test_n @ w + b
    p_test = 1.0 / (1.0 + np.exp(-np.clip(z_test, -30, 30)))
    y_pred = (p_test > 0.5).astype(int)
    
    tp = int(((y_pred == 1) & (y_test == 1)).sum())
    fp = int(((y_pred == 1) & (y_test == 0)).sum())
    fn = int(((y_pred == 0) & (y_test == 1)).sum())
    tn = int(((y_pred == 0) & (y_test == 0)).sum())
    accuracy = (tp + tn) / len(y_test)
    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    auc_val = auc(y_test.astype(int), p_test)
    P(f"  TP={tp} FP={fp} FN={fn} TN={tn}")
    P(f"  accuracy:  {accuracy*100:.2f}%")
    P(f"  precision: {precision*100:.2f}% (of predicted buys, {precision*100:.1f}% actually rise)")
    P(f"  recall:    {recall*100:.2f}% (of actually rises, caught {recall*100:.1f}%)")
    P(f"  AUC:       {auc_val:.3f}")
    P(f"  baseline:  {y_test.mean()*100:.2f}% (always guess 0)")

    # 9. Predict latest
    P("\n【９】 Predict current (all stocks)")
    latest_X = []
    latest_meta = []
    for iid, (dt, feat, sym) in latest_features.items():
        latest_X.append(feat)
        latest_meta.append((iid, sym, dt, feat))
    
    if not latest_X:
        sys.exit("  ✗ no latest features")
    
    latest_X_arr = np.array(latest_X, dtype=float)
    latest_X_n = (latest_X_arr - X_mean) / X_std
    z_lat = latest_X_n @ w + b
    p_lat = 1.0 / (1.0 + np.exp(-np.clip(z_lat, -30, 30)))
    P(f"  predicted: {len(p_lat)} stocks")
    P(f"  prob distribution: min={p_lat.min():.3f} max={p_lat.max():.3f} mean={p_lat.mean():.3f}")

    # 10. Save predictions to DB
    P("\n【１０】 Save to ml_stock_predictions")
    INS = """INSERT INTO ml_stock_predictions (
        run_id, symbol, instrument_id, prediction_date, model_version,
        predicted_prob, prediction_score, action_signal, confidence_bin,
        reversal_flag, ret_1d, ret_5d, ret_20d, ret_60d, drawdown_20, peak_days_ago,
        features_json, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"""
    batch = []
    ts_now = datetime.now().isoformat()
    for i, (iid, sym, dt, feat) in enumerate(latest_meta):
        p = float(p_lat[i])
        score = round(p * 100, 2)
        
        # Classify
        if p >= 0.65: action = "BUY"
        elif p >= 0.5: action = "WATCH"
        elif p >= 0.35: action = "NEUTRAL"
        else: action = "AVOID"
        
        # Reversal detection (golden signal)
        ret_60d = float(feat[4])   # index 4 in features
        ret_20d = float(feat[3])
        dd = float(feat[19])
        peak_days = float(feat[18]) * 20  # was normalized
        reversal = 0
        if ret_60d > 0.20 and dd < -0.05 and peak_days >= 2 and p < 0.5:
            reversal = 1
            action = "SELL_WARNING"
        
        conf = "high" if abs(p - 0.5) > 0.2 else "medium" if abs(p - 0.5) > 0.1 else "low"
        
        batch.append((
            TS, sym, iid, dt, "logreg_v1",
            round(p, 4), score, action, conf, reversal,
            round(float(feat[0]), 4), round(float(feat[1]), 4),
            round(float(feat[3]), 4), round(float(feat[4]), 4),
            round(dd, 4), round(peak_days, 1),
            json.dumps({"features": [round(float(x), 4) for x in feat]}),
            ts_now
        ))
    cur.executemany(INS, batch)
    con.commit()
    P(f"  saved: {len(batch)} predictions")

    # 11. Save model
    model_blob = pickle.dumps({"w": w, "b": b, "X_mean": X_mean, "X_std": X_std,
                               "feature_names": list(range(20)),
                               "target_return": TARGET_RETURN, "horizon": TARGET_HORIZON})
    cur.execute("""INSERT OR REPLACE INTO ml_model_runs
        (run_id, trained_at, n_stocks, n_samples_train, n_samples_test, n_features,
         accuracy, precision_, recall_, auc, target_return, target_horizon, model_blob)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (TS, ts_now, len(latest_meta), len(X_train), len(X_test), X_all.shape[1],
         round(accuracy, 4), round(precision, 4), round(recall, 4), round(auc_val, 4),
         TARGET_RETURN, TARGET_HORIZON, model_blob))
    con.commit()

    # 12. Reports + JSON
    P("\n【۱۲】 Export JSON + report")

    def dump(sql, fname):
        rows = [dict(r) for r in cur.execute(sql).fetchall()]
        (OUT / fname).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
        return len(rows)

    n_buy = dump("SELECT symbol, prediction_score, predicted_prob, ret_5d, ret_20d, ret_60d, drawdown_20, confidence_bin FROM ml_stock_predictions WHERE action_signal='BUY' ORDER BY prediction_score DESC LIMIT 30", "11_buy_candidates.json")
    n_watch = dump("SELECT symbol, prediction_score, predicted_prob, ret_5d, ret_20d FROM ml_stock_predictions WHERE action_signal='WATCH' ORDER BY prediction_score DESC LIMIT 30", "12_watch.json")
    n_rev = dump("SELECT symbol, prediction_score, ret_60d, ret_20d, drawdown_20, peak_days_ago, predicted_prob FROM ml_stock_predictions WHERE reversal_flag=1 ORDER BY prediction_score ASC LIMIT 30", "13_reversal_signals.json")
    n_avoid = dump("SELECT symbol, prediction_score, ret_5d, ret_20d, ret_60d FROM ml_stock_predictions WHERE action_signal='AVOID' ORDER BY prediction_score ASC LIMIT 30", "14_avoid.json")

    P(f"  BUY candidates:    {n_buy}")
    P(f"  WATCH:             {n_watch}")
    P(f"  SELL_WARNING:      {n_rev}")
    P(f"  AVOID:             {n_avoid}")

    # Print top picks
    P("\n【۱۳】 Top 10 BUY candidates")
    for r in cur.execute("SELECT symbol, prediction_score, ret_20d, ret_60d, confidence_bin FROM ml_stock_predictions WHERE action_signal='BUY' ORDER BY prediction_score DESC LIMIT 10"):
        P(f"  {r['symbol']:<15} score={r['prediction_score']:>5.1f}  20d={r['ret_20d']*100 if r['ret_20d'] is not None else 0:>+6.1f}%  60d={r['ret_60d']*100 if r['ret_60d'] is not None else 0:>+6.1f}%  {r['confidence_bin']}")

    P("\n【۱۴】 Top 10 SELL WARNINGS (the golden signal)")
    for r in cur.execute("SELECT symbol, prediction_score, ret_60d, ret_20d, drawdown_20, peak_days_ago FROM ml_stock_predictions WHERE reversal_flag=1 ORDER BY prediction_score ASC LIMIT 10"):
        P(f"  {r['symbol']:<15} 60d={r['ret_60d']*100:>+7.1f}%  20d={r['ret_20d']*100:>+7.1f}%  drawdown={r['drawdown_20']*100:>+6.1f}%  peak={r['peak_days_ago']:.0f}d ago")

    # Metrics summary
    P("\n【۱۵】 Model metrics")
    P(f"  accuracy: {accuracy*100:.1f}% (baseline {y_test.mean()*100:.1f}%)")
    P(f"  precision: {precision*100:.1f}%")
    P(f"  recall: {recall*100:.1f}%")
    P(f"  AUC: {auc_val:.3f}")
    P(f"  precision lift: {(precision/y_test.mean()):.2f}x above random")

    P(f"\n  elapsed: {time.time()-t0:.0f}s")

    (OUT / f"b17_report_{TS}.txt").write_text(f"B17 ML MODEL — {TS}\n\nAccuracy: {accuracy*100:.2f}%\nPrecision: {precision*100:.2f}%\nRecall: {recall*100:.2f}%\nAUC: {auc_val:.3f}\nBUY: {n_buy}\nSELL_WARNING: {n_rev}\n")

    con.close()
    P(f"\n✅ B17 COMPLETE")

if __name__ == "__main__":
    main()
