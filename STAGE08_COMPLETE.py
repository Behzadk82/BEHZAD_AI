#!/usr/bin/env python3
"""
STAGE 08 — AI/ML PURE NUMPY (no sklearn)
========================================
LogisticRegression (Adam) + GaussianNB + Ensemble
همه چیز فقط numpy + sqlite3 — هیچ نصبی لازم نیست.
"""
import sqlite3, pickle, time, sys, json
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB_PATH = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
ROOT = Path("/storage/emulated/0/Download/BEHZAD_AI")
OUT = ROOT / "reports" / "stage08"
OUT.mkdir(parents=True, exist_ok=True)
MODELS_DIR = OUT / "models"
MODELS_DIR.mkdir(exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
TARGET_THRESHOLD = 0.05
FORWARD_DAYS = 5
MIN_HISTORY = 100
LOOKBACK = 130

def P(s=""): print(s, flush=True)


# ═══════════════════════════════════════════════════════
# ML ALGORITHMS (pure numpy)
# ═══════════════════════════════════════════════════════

def auc_score(y_true, y_score):
    y_true = np.asarray(y_true, dtype=float)
    y_score = np.asarray(y_score, dtype=float)
    n_pos = y_true.sum()
    n_neg = len(y_true) - n_pos
    if n_pos == 0 or n_neg == 0:
        return 0.5
    order = np.argsort(y_score)
    ranks = np.empty(len(y_score))
    ranks[order] = np.arange(1, len(y_score) + 1)
    sum_ranks_pos = ranks[y_true == 1].sum()
    auc = (sum_ranks_pos - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)
    return float(auc)


def accuracy(y_true, y_pred):
    return float((y_true == y_pred).mean())


def precision_score(y_true, y_pred):
    tp = ((y_true == 1) & (y_pred == 1)).sum()
    fp = ((y_true == 0) & (y_pred == 1)).sum()
    return float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0


def recall_score(y_true, y_pred):
    tp = ((y_true == 1) & (y_pred == 1)).sum()
    fn = ((y_true == 1) & (y_pred == 0)).sum()
    return float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0


class LogisticRegressionNumpy:
    def __init__(self, lr=0.01, epochs=500, l2=1e-3, class_weight='balanced'):
        self.lr = lr
        self.epochs = epochs
        self.l2 = l2
        self.class_weight = class_weight

    def _sample_weights(self, y):
        if self.class_weight == 'balanced':
            n = len(y)
            n_pos = (y == 1).sum()
            n_neg = n - n_pos
            wp = n / (2.0 * n_pos) if n_pos > 0 else 1.0
            wn = n / (2.0 * n_neg) if n_neg > 0 else 1.0
            sw = np.where(y == 1, wp, wn)
        else:
            sw = np.ones(len(y))
        return sw / sw.mean()

    def fit(self, X, y):
        n, d = X.shape
        sw = self._sample_weights(y)
        w = np.zeros(d); b = 0.0
        mw = np.zeros(d); vw = np.zeros(d)
        mb = 0.0; vb = 0.0
        b1, b2, eps = 0.9, 0.999, 1e-8
        for t in range(1, self.epochs + 1):
            z = X @ w + b
            p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
            err = (p - y) * sw
            gw = (X.T @ err) / n + self.l2 * w
            gb = float(err.mean())
            mw = b1 * mw + (1 - b1) * gw
            vw = b2 * vw + (1 - b2) * (gw ** 2)
            mb = b1 * mb + (1 - b1) * gb
            vb = b2 * vb + (1 - b2) * (gb ** 2)
            mh = mw / (1 - b1 ** t); vh = vw / (1 - b2 ** t)
            mbh = mb / (1 - b1 ** t); vbh = vb / (1 - b2 ** t)
            w -= self.lr * mh / (np.sqrt(vh) + eps)
            b -= self.lr * mbh / (np.sqrt(vbh) + eps)
        self.w = w; self.b = b
        return self

    def predict_proba(self, X):
        z = X @ self.w + self.b
        return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))

    def predict(self, X):
        return (self.predict_proba(X) >= 0.5).astype(int)


class GaussianNBNumpy:
    def fit(self, X, y):
        self.classes = np.unique(y)
        self.priors = {}
        self.means = {}
        self.vars = {}
        for c in self.classes:
            mask = y == c
            self.priors[c] = float(mask.mean())
            self.means[c] = X[mask].mean(axis=0)
            self.vars[c] = X[mask].var(axis=0) + 1e-6
        return self

    def predict_proba(self, X):
        log_priors = np.array([np.log(max(self.priors[c], 1e-12)) for c in self.classes])
        log_l = np.zeros((len(X), len(self.classes)))
        for i, c in enumerate(self.classes):
            m = self.means[c]; v = self.vars[c]
            log_l[:, i] = log_priors[i] - 0.5 * np.sum(
                np.log(2 * np.pi * v) + (X - m) ** 2 / v, axis=1)
        log_l -= log_l.max(axis=1, keepdims=True)
        probs = np.exp(log_l)
        probs /= probs.sum(axis=1, keepdims=True)
        if 1 in self.classes:
            return probs[:, list(self.classes).index(1)]
        return np.zeros(len(X))


# ═══════════════════════════════════════════════════════
# DATA
# ═══════════════════════════════════════════════════════

def get_conn():
    con = sqlite3.connect(DB_PATH, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    return con


def build_features_from_rows(rows, ind, at_index=None):
    closes = np.array([r['close'] for r in rows])
    volumes = np.array([r['volume'] for r in rows])
    dates = [r['date'] for r in rows]
    i = at_index if at_index is not None else len(rows) - 1
    c = closes[i]
    if c <= 10: return None
    r1 = (c - closes[i-1]) / closes[i-1] if i >= 1 and closes[i-1] > 0 else 0
    r5 = (c - closes[i-5]) / closes[i-5] if i >= 5 and closes[i-5] > 0 else 0
    r10 = (c - closes[i-10]) / closes[i-10] if i >= 10 and closes[i-10] > 0 else 0
    r20 = (c - closes[i-20]) / closes[i-20] if i >= 20 and closes[i-20] > 0 else 0
    r60 = (c - closes[i-60]) / closes[i-60] if i >= 60 and closes[i-60] > 0 else 0
    if i >= 20:
        rets = np.diff(closes[i-20:i+1]) / np.maximum(closes[i-20:i], 1e-9)
        rets = rets[np.isfinite(rets) & (np.abs(rets) < 0.5)]
        vol20 = float(rets.std()) if len(rets) > 5 else 0.0
    else:
        vol20 = 0.0
    d = dates[i]
    sma20 = ind.get('SMA_20_1d', {}); sma50 = ind.get('SMA_50_1d', {})
    rsi = ind.get('RSI_14_1d', {})
    ml_v = ind.get('MACD_line_12_26_9_1d', {}).get(d)
    ms_v = ind.get('MACD_signal_12_26_9_1d', {}).get(d)
    atr_v = ind.get('ATR_14_1d', {}).get(d)
    bu_v = ind.get('BB_up_20_2_1d', {}).get(d)
    bl_v = ind.get('BB_low_20_2_1d', {}).get(d)
    s20 = sma20.get(d); s50 = sma50.get(d); rsi_v = rsi.get(d)
    sma20_r = (c / s20 - 1) if s20 and s20 > 0 else 0
    sma50_r = (c / s50 - 1) if s50 and s50 > 0 else 0
    macd_diff = (ml_v - ms_v) if ml_v is not None and ms_v is not None else 0
    atr_pct = (atr_v / c) if atr_v and c > 0 else 0
    bb_pos = ((c - bl_v) / (bu_v - bl_v) - 0.5) if bu_v and bl_v and (bu_v - bl_v) > 0 else 0
    v_avg = volumes[max(0, i-20):i].mean() if i >= 20 else volumes[i]
    vol_ratio = (volumes[i] / v_avg - 1) if v_avg > 0 else 0
    w = min(252, i + 1)
    highs = np.array([r['high'] for r in rows])
    lows = np.array([r['low'] for r in rows])
    h52 = float(highs[i-w+1:i+1].max())
    l52 = float(lows[i-w+1:i+1].min())
    pos52 = ((c - l52) / (h52 - l52) - 0.5) if (h52 - l52) > 0 else 0
    feats = [
        float(np.clip(r1, -0.5, 0.5)),
        float(np.clip(r5, -1.0, 1.0)),
        float(np.clip(r10, -1.5, 1.5)),
        float(np.clip(r20, -2.0, 2.0)),
        float(np.clip(r60, -3.0, 3.0)),
        float(np.clip(vol20, 0, 0.5)),
        float(np.clip(sma20_r, -0.5, 0.5)),
        float(np.clip(sma50_r, -0.5, 0.5)),
        (rsi_v / 100.0) if rsi_v is not None else 0.5,
        float(np.clip(macd_diff / c, -0.1, 0.1)) if c > 0 else 0.0,
        float(np.clip(atr_pct, 0, 0.1)),
        float(np.clip(bb_pos, -1, 1)),
        float(np.clip(vol_ratio, -1, 3)),
        float(np.clip(pos52, -1, 1)),
    ]
    if not all(np.isfinite(f) for f in feats):
        return None
    return feats


def load_data(con):
    cur = con.cursor()
    P("\n[1] Stocks")
    stocks = cur.execute("""
        SELECT h.instrument_id, MAX(i.symbol) as symbol
        FROM market_history_records h
        INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
        LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
        WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
          AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
          AND h.volume > 0
        GROUP BY h.instrument_id HAVING COUNT(*) >= ?
    """, (MIN_HISTORY,)).fetchall()
    P("  " + str(len(stocks)) + " stocks")

    P("\n[2] Indicators")
    ind_keys = ('SMA_20_1d','SMA_50_1d','RSI_14_1d','MACD_line_12_26_9_1d',
                'MACD_signal_12_26_9_1d','ATR_14_1d','BB_up_20_2_1d','BB_low_20_2_1d')
    ph = ','.join(['?'] * len(ind_keys))
    ind_by_sym = defaultdict(dict)
    for row in cur.execute("SELECT symbol, calculation_key, result_json FROM indicator_calculation_runs WHERE calculation_key IN (" + ph + ")", ind_keys):
        try:
            arr = json.loads(row['result_json'])
            ind_by_sym[row['symbol']][row['calculation_key']] = {str(x['date']): x['value'] for x in arr}
        except: pass
    P("  " + str(len(ind_by_sym)) + " symbols")

    P("\n[3] OHLCV history (last " + str(LOOKBACK) + " days)")
    stock_ids = [s['instrument_id'] for s in stocks]
    sym_map = {s['instrument_id']: s['symbol'] for s in stocks}
    hist = defaultdict(list)
    for bi in range(0, len(stock_ids), 100):
        chunk = stock_ids[bi:bi+100]
        iph = ','.join(['?'] * len(chunk))
        for r in cur.execute("""
            SELECT instrument_id, source_date_raw as d, high_price, low_price, close_price, volume
            FROM market_history_records
            WHERE instrument_id IN (""" + iph + """) AND volume > 0
              AND source_date_raw >= (
                  SELECT source_date_raw FROM market_history_records h2
                  WHERE h2.instrument_id = market_history_records.instrument_id AND h2.volume > 0
                  ORDER BY h2.source_date_raw DESC LIMIT 1 OFFSET """ + str(LOOKBACK-1) + """
              )
            ORDER BY instrument_id, source_date_raw
        """, chunk):
            hist[r['instrument_id']].append({
                'date': str(r['d']),
                'high': float(r['high_price'] or 0),
                'low': float(r['low_price'] or 0),
                'close': float(r['close_price'] or 0),
                'volume': float(r['volume'] or 0),
            })
    P("  " + str(len(hist)) + " loaded")
    return stocks, sym_map, ind_by_sym, hist


def build_dataset(stocks, sym_map, ind_by_sym, hist):
    P("\n[4] Feature matrix")
    X_rows, y_rows, meta = [], [], []
    for iid, rows in hist.items():
        if len(rows) < 60 + FORWARD_DAYS: continue
        sym = sym_map[iid]
        ind = ind_by_sym.get(sym, {})
        closes = np.array([r['close'] for r in rows])
        dates = [r['date'] for r in rows]
        for i in range(60, len(rows) - FORWARD_DAYS):
            feats = build_features_from_rows(rows, ind, at_index=i)
            if feats is None: continue
            c = closes[i]
            fut = (closes[i + FORWARD_DAYS] - c) / c if c > 0 else 0
            label = 1 if fut > TARGET_THRESHOLD else 0
            X_rows.append(feats)
            y_rows.append(label)
            meta.append((iid, sym, dates[i]))
    X = np.array(X_rows); y = np.array(y_rows)
    P("  X=" + str(X.shape) + " positive=" + str(int(y.sum())) + "/" + str(len(y)) + " (" + format(y.mean()*100, ".2f") + "%)")
    return X, y, meta


def predict_latest(stocks, sym_map, ind_by_sym, hist):
    cur = None
    latest_X, latest_meta = [], []
    for iid, rows in hist.items():
        if len(rows) < 60: continue
        sym = sym_map[iid]
        ind = ind_by_sym.get(sym, {})
        feats = build_features_from_rows(rows, ind)
        if feats is None: continue
        d = rows[-1]['date']
        c = rows[-1]['close']
        latest_X.append(feats)
        latest_meta.append((iid, sym, d, c))
    return np.array(latest_X), latest_meta


def main():
    t0 = time.time()
    P("=" * 60)
    P("STAGE 08 — PURE NUMPY ML")
    P("Started: " + TS)
    P("=" * 60)

    con = get_conn()
    try:
        stocks, sym_map, ind_by_sym, hist = load_data(con)
        if not hist:
            P("FATAL: no data"); return 1

        X, y, meta = build_dataset(stocks, sym_map, ind_by_sym, hist)
        if len(X) < 500:
            P("FATAL: insufficient data " + str(len(X))); return 1

        P("\n[5] Time-based split")
        dates = np.array([m[2] for m in meta])
        order = np.argsort(dates)
        X = X[order]; y = y[order]
        meta = [meta[i] for i in order]
        split = int(len(X) * 0.7)
        X_tr = X[:split]; X_te = X[split:]
        y_tr = y[:split]; y_te = y[split:]
        P("  train=" + str(len(X_tr)) + " test=" + str(len(X_te)))
        P("  train pos=" + format(y_tr.mean()*100, ".2f") + "% test pos=" + format(y_te.mean()*100, ".2f") + "%")

        X_mean = X_tr.mean(axis=0)
        X_std = X_tr.std(axis=0) + 1e-8
        X_tr_s = (X_tr - X_mean) / X_std
        X_te_s = (X_te - X_mean) / X_std

        P("\n[6] Train models")
        results = {}

        # Logistic
        t1 = time.time()
        lr = LogisticRegressionNumpy(lr=0.01, epochs=500, l2=1e-3)
        lr.fit(X_tr_s, y_tr)
        p_lr = lr.predict_proba(X_te_s)
        pred_lr = (p_lr >= 0.5).astype(int)
        results['Logistic'] = {
            'auc': auc_score(y_te, p_lr), 'acc': accuracy(y_te, pred_lr),
            'prec': precision_score(y_te, pred_lr), 'rec': recall_score(y_te, pred_lr),
            'proba': p_lr, 'model': lr, 'time': time.time() - t1}
        r = results['Logistic']
        P("  Logistic   AUC=" + format(r['auc'], ".3f") + " acc=" + format(r['acc'], ".3f") + " prec=" + format(r['prec'], ".3f") + " rec=" + format(r['rec'], ".3f") + " (" + format(r['time'], ".1f") + "s)")

        # NB
        t1 = time.time()
        nb = GaussianNBNumpy()
        nb.fit(X_tr_s, y_tr)
        p_nb = nb.predict_proba(X_te_s)
        pred_nb = (p_nb >= 0.5).astype(int)
        results['NaiveBayes'] = {
            'auc': auc_score(y_te, p_nb), 'acc': accuracy(y_te, pred_nb),
            'prec': precision_score(y_te, pred_nb), 'rec': recall_score(y_te, pred_nb),
            'proba': p_nb, 'model': nb, 'time': time.time() - t1}
        r = results['NaiveBayes']
        P("  NaiveBayes AUC=" + format(r['auc'], ".3f") + " acc=" + format(r['acc'], ".3f") + " prec=" + format(r['prec'], ".3f") + " rec=" + format(r['rec'], ".3f") + " (" + format(r['time'], ".1f") + "s)")

        # Ensemble
        p_ens = 0.6 * p_lr + 0.4 * p_nb
        pred_ens = (p_ens >= 0.5).astype(int)
        results['Ensemble'] = {
            'auc': auc_score(y_te, p_ens), 'acc': accuracy(y_te, pred_ens),
            'prec': precision_score(y_te, pred_ens), 'rec': recall_score(y_te, pred_ens),
            'proba': p_ens, 'model': None, 'time': 0}
        r = results['Ensemble']
        P("  Ensemble   AUC=" + format(r['auc'], ".3f") + " acc=" + format(r['acc'], ".3f") + " prec=" + format(r['prec'], ".3f") + " rec=" + format(r['rec'], ".3f"))

        best = max(results, key=lambda k: results[k]['auc'])
        P("\n  BEST: " + best + "  AUC=" + format(results[best]['auc'], ".3f"))

        P("\n[7] Feature importance (Logistic |w|)")
        feat_names = ["ret_1d","ret_5d","ret_10d","ret_20d","ret_60d","vol20",
                      "sma20_r","sma50_r","rsi","macd","atr","bb","vol_ratio","pos52"]
        imp = np.abs(lr.w)
        for fn, v in sorted(zip(feat_names, imp), key=lambda x: -x[1])[:8]:
            P("  " + fn.ljust(15) + " " + format(v, ".4f"))

        P("\n[8] Predictions")
        latest_X, latest_meta = predict_latest(stocks, sym_map, ind_by_sym, hist)
        if len(latest_X) == 0:
            P("  no predictions"); return 0

        latest_X_s = (latest_X - X_mean) / X_std
        if best == 'Ensemble':
            proba = 0.6 * lr.predict_proba(latest_X_s) + 0.4 * nb.predict_proba(latest_X_s)
        else:
            proba = results[best]['model'].predict_proba(latest_X_s)

        cur = con.cursor()
        existing = [c[1] for c in cur.execute("PRAGMA table_info(ml_stock_predictions)").fetchall()]
        if not existing:
            cur.execute("""CREATE TABLE ml_stock_predictions (
                pred_id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT,
                symbol TEXT, instrument_id TEXT, prediction_date TEXT,
                model_version TEXT, predicted_prob REAL, prediction_score REAL,
                action_signal TEXT, confidence_bin TEXT, close_price REAL, created_at TEXT)""")
        cur.execute("DELETE FROM ml_stock_predictions WHERE run_id LIKE 'stage08_%'")
        run_id = "stage08_" + TS
        ts_now = datetime.now().isoformat()
        saved = 0
        for i, (iid, sym, d, close) in enumerate(latest_meta):
            prob = float(proba[i])
            score = prob * 100
            if prob >= 0.6: action = "BUY"
            elif prob >= 0.45: action = "WATCH"
            elif prob >= 0.3: action = "NEUTRAL"
            else: action = "AVOID"
            conf = "high" if abs(prob - 0.5) > 0.2 else "medium" if abs(prob - 0.5) > 0.1 else "low"
            try:
                cur.execute("""INSERT INTO ml_stock_predictions
                    (run_id, symbol, instrument_id, prediction_date, model_version,
                     predicted_prob, prediction_score, action_signal, confidence_bin,
                     close_price, created_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (run_id, sym, iid, d, best, prob, score, action, conf, close, ts_now))
                saved += 1
            except: pass
        con.commit()
        P("  saved: " + str(saved) + " predictions")

        P("\n[9] Save artifacts")
        for name, r in results.items():
            if r['model'] is not None:
                try:
                    with open(MODELS_DIR / (name + "_" + TS + ".pkl"), 'wb') as f:
                        pickle.dump({'model': r['model'], 'metrics': {
                            'auc': r['auc'], 'accuracy': r['acc'],
                            'precision': r['prec'], 'recall': r['rec']}}, f)
                except: pass
        with open(MODELS_DIR / ("scaler_" + TS + ".pkl"), 'wb') as f:
            pickle.dump({'mean': X_mean, 'std': X_std}, f)
        meta_out = {'timestamp': TS, 'best_model': best,
                    'target_threshold': TARGET_THRESHOLD,
                    'forward_days': FORWARD_DAYS,
                    'results': {n: {'auc': r['auc'], 'acc': r['acc'],
                                    'prec': r['prec'], 'rec': r['rec']}
                                for n, r in results.items()}}
        (MODELS_DIR / ("metadata_" + TS + ".json")).write_text(json.dumps(meta_out, indent=2))
        P("  saved to " + str(MODELS_DIR))

        P("\n" + "=" * 60)
        P("FINAL SUMMARY")
        P("=" * 60)
        P("  Dataset: " + str(X.shape))
        P("  Positive rate: " + format(y.mean()*100, ".2f") + "%")
        P("  Best model: " + best)
        P("  Best AUC: " + format(results[best]['auc'], ".3f"))
        P("  Predictions saved: " + str(saved))
        P("  Total time: " + str(int(time.time() - t0)) + "s")
        P("\n✅ STAGE 08 COMPLETE")
    finally:
        con.close()


if __name__ == "__main__":
    try:
        sys.exit(main() or 0)
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
