#!/usr/bin/env python3
"""STAGE 02 — INDICATORS EXPANSION (~45 new)"""
import sqlite3, json, sys, time, hashlib
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)


def ema(x, n):
    a = 2.0/(n+1); r = np.empty(len(x)); r[0] = x[0]
    for i in range(1, len(x)): r[i] = a*x[i] + (1-a)*r[i-1]
    return r

def sma(x, n):
    r = np.full(len(x), np.nan)
    if len(x) >= n:
        cs = np.cumsum(x); r[n-1] = cs[n-1]/n
        for i in range(n, len(x)): r[i] = (cs[i] - cs[i-n])/n
    return r

def wma(x, n):
    w = np.arange(1, n+1, dtype=float); ws = w.sum()
    r = np.full(len(x), np.nan)
    for i in range(n-1, len(x)): r[i] = np.dot(x[i-n+1:i+1], w) / ws
    return r

def rma(x, n):
    a = 1.0/n; r = np.full(len(x), np.nan)
    if len(x) > n:
        r[n-1] = x[:n].mean()
        for i in range(n, len(x)): r[i] = a*x[i] + (1-a)*r[i-1]
    return r


def compute_indicators(c, h, l, o, v, dates):
    n = len(c)
    result = {}
    
    def save(code, values, params=None):
        if values is None or len(values) != n: return
        rows = []
        for i in range(n):
            val = values[i]
            if np.isfinite(val): rows.append({"date": dates[i], "value": round(float(val), 6)})
        if rows: result[code] = {"rows": rows, "params": params or {}}
    
    # WMA_20
    try: save("WMA_20_1d", wma(c, 20), {"period": 20})
    except: pass
    # VWMA_20
    try:
        vw = c * v; vwma20 = np.full(n, np.nan)
        for i in range(19, n):
            sv = v[i-19:i+1].sum()
            if sv > 0: vwma20[i] = vw[i-19:i+1].sum() / sv
        save("VWMA_20_1d", vwma20, {"period": 20})
    except: pass
    # SMMA_14
    try: save("SMMA_14_1d", rma(c, 14), {"period": 14})
    except: pass
    # DEMA_20
    try:
        e20 = ema(c, 20); save("DEMA_20_1d", 2*e20 - ema(e20, 20), {"period": 20})
    except: pass
    # TEMA_20
    try:
        e20 = ema(c, 20); e20_2 = ema(e20, 20); e20_3 = ema(e20_2, 20)
        save("TEMA_20_1d", 3*e20 - 3*e20_2 + e20_3, {"period": 20})
    except: pass
    # HMA_20
    try:
        w10 = wma(c, 10); w20 = wma(c, 20)
        hma_raw = np.where(np.isfinite(w10) & np.isfinite(w20), 2*w10 - w20, np.nan)
        sq = 4; w = np.arange(1, sq+1, dtype=float); ws = w.sum()
        hma = np.full(n, np.nan)
        for i in range(sq-1, n):
            seg = hma_raw[i-sq+1:i+1]
            if np.all(np.isfinite(seg)): hma[i] = np.dot(seg, w) / ws
        save("HMA_20_1d", hma, {"period": 20})
    except: pass
    # ZLEMA_20
    try:
        zl_in = np.where(np.arange(n) >= 20, 2*c - np.roll(c, 20), c)
        save("ZLEMA_20_1d", ema(zl_in, 20), {"period": 20})
    except: pass
    # KAMA
    try:
        er_p = 10; fast = 2; slow = 30; ka = np.full(n, np.nan)
        if n > er_p + 1:
            ka[er_p] = c[er_p]
            for i in range(er_p+1, n):
                direction = abs(c[i] - c[i-er_p])
                vol = sum(abs(c[j] - c[j-1]) for j in range(i-er_p+1, i+1))
                er = direction / vol if vol > 0 else 0
                sc = (er * (2.0/(fast+1) - 2.0/(slow+1)) + 2.0/(slow+1)) ** 2
                ka[i] = ka[i-1] + sc * (c[i] - ka[i-1])
        save("KAMA_10_2_30_1d", ka, {"er_period": 10, "fast": 2, "slow": 30})
    except: pass
    # TRUE_RANGE
    tr = np.zeros(n)
    if n > 0:
        tr[0] = h[0] - l[0]
        for i in range(1, n):
            tr[i] = max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
    save("TRUE_RANGE_1d", tr)
    # NATR_14
    try:
        atr14 = rma(tr, 14)
        natr = np.where(c > 0, atr14 / c * 100, np.nan)
        save("NATR_14_1d", natr, {"period": 14})
    except: pass
    # ADX + DI
    try:
        p_dm = np.zeros(n); n_dm = np.zeros(n)
        for i in range(1, n):
            up = h[i] - h[i-1]; dn = l[i-1] - l[i]
            if up > dn and up > 0: p_dm[i] = up
            if dn > up and dn > 0: n_dm[i] = dn
        tr14 = rma(tr, 14)
        pdi = 100 * rma(p_dm, 14) / np.maximum(tr14, 1e-9)
        ndi = 100 * rma(n_dm, 14) / np.maximum(tr14, 1e-9)
        dx = 100 * np.abs(pdi - ndi) / np.maximum(pdi + ndi, 1e-9)
        save("DI_PLUS_14_1d", pdi, {"period": 14})
        save("DI_MINUS_14_1d", ndi, {"period": 14})
        save("ADX_14_1d", rma(dx, 14), {"period": 14})
    except: pass
    # AROON
    try:
        arn_up = np.full(n, np.nan); arn_dn = np.full(n, np.nan)
        for i in range(24, n):
            arn_up[i] = np.argmax(h[i-24:i+1]) / 25 * 100
            arn_dn[i] = np.argmin(l[i-24:i+1]) / 25 * 100
        save("AROON_UP_25_1d", arn_up, {"period": 25})
        save("AROON_DOWN_25_1d", arn_dn, {"period": 25})
        save("AROON_OSC_25_1d", arn_up - arn_dn, {"period": 25})
    except: pass
    # VHF_28
    try:
        vhf = np.full(n, np.nan)
        for i in range(27, n):
            denom = sum(abs(c[j] - c[j-1]) for j in range(i-27+1, i+1))
            if denom > 0: vhf[i] = abs(h[i] - l[i-27]) / denom
        save("VHF_28_1d", vhf, {"period": 28})
    except: pass
    # CCI
    try:
        tp = (h + l + c) / 3; cci = np.full(n, np.nan)
        for i in range(19, n):
            sma_tp = tp[i-19:i+1].mean()
            mad = np.mean(np.abs(tp[i-19:i+1] - sma_tp))
            cci[i] = (tp[i] - sma_tp) / (0.015 * mad) if mad > 0 else 0
        save("CCI_20_1d", cci, {"period": 20})
    except: pass
    # WILLIAMS %R
    try:
        wr = np.full(n, np.nan)
        for i in range(13, n):
            hh = h[i-13:i+1].max(); ll = l[i-13:i+1].min()
            if hh > ll: wr[i] = -100 * (hh - c[i]) / (hh - ll)
        save("WILLIAMS_R_14_1d", wr, {"period": 14})
    except: pass
    # ROC_12
    try:
        roc = np.full(n, np.nan)
        for i in range(12, n):
            if c[i-12] > 0: roc[i] = (c[i] - c[i-12]) / c[i-12] * 100
        save("ROC_12_1d", roc, {"period": 12})
    except: pass
    # MOMENTUM_10
    try:
        m = np.full(n, np.nan)
        for i in range(10, n): m[i] = c[i] - c[i-10]
        save("MOMENTUM_10_1d", m, {"period": 10})
    except: pass
    # CMO_14
    try:
        cmo = np.full(n, np.nan)
        for i in range(14, n):
            ups = sum(c[j]-c[j-1] for j in range(i-13, i+1) if c[j] > c[j-1])
            dns = sum(c[j-1]-c[j] for j in range(i-13, i+1) if c[j] < c[j-1])
            tot = ups + dns
            if tot > 0: cmo[i] = 100 * (ups - dns) / tot
        save("CMO_14_1d", cmo, {"period": 14})
    except: pass
    # AWESOME_OSC
    try:
        mp = (h + l) / 2
        save("AWESOME_OSC_1d", sma(mp, 5) - sma(mp, 34), {"fast": 5, "slow": 34})
    except: pass
    # PPO
    try:
        e12 = ema(c, 12); e26 = ema(c, 26)
        ppo = np.where(e26 != 0, (e12 - e26) / e26 * 100, np.nan)
        save("PPO_12_26_1d", ppo, {"fast": 12, "slow": 26})
    except: pass
    # TRIX_15
    try:
        e1 = ema(c, 15); e2 = ema(e1, 15); e3 = ema(e2, 15)
        trix = np.full(n, np.nan)
        for i in range(1, n):
            if e3[i-1] != 0: trix[i] = (e3[i] - e3[i-1]) / e3[i-1] * 100
        save("TRIX_15_1d", trix, {"period": 15})
    except: pass
    # STOCH_RSI
    try:
        delta = np.diff(c, prepend=c[0])
        gain = np.where(delta > 0, delta, 0.0)
        loss = np.where(delta < 0, -delta, 0.0)
        rsi = 100 - 100/(1 + rma(gain, 14)/np.maximum(rma(loss, 14), 1e-9))
        stoch_rsi = np.full(n, np.nan)
        for i in range(14, n):
            rmax = np.nanmax(rsi[i-13:i+1]); rmin = np.nanmin(rsi[i-13:i+1])
            if rmax > rmin: stoch_rsi[i] = (rsi[i] - rmin) / (rmax - rmin) * 100
        save("STOCH_RSI_14_1d", stoch_rsi, {"period": 14})
    except: pass
    # BB_WIDTH
    try:
        s20 = sma(c, 20); std20 = np.full(n, np.nan)
        for i in range(19, n): std20[i] = np.std(c[i-19:i+1], ddof=0)
        bbw = np.where(s20 > 0, (4 * std20) / s20 * 100, np.nan)
        save("BB_WIDTH_20_1d", bbw, {"period": 20})
    except: pass
    # STDDEV_20
    try:
        std20 = np.full(n, np.nan)
        for i in range(19, n): std20[i] = np.std(c[i-19:i+1], ddof=0)
        save("STDDEV_20_1d", std20, {"period": 20})
    except: pass
    # HIST_VOL
    try:
        rets = np.diff(c, prepend=c[0]) / np.maximum(c, 1e-9)
        hv = np.full(n, np.nan)
        for i in range(19, n): hv[i] = np.std(rets[i-19:i+1], ddof=0) * np.sqrt(252) * 100
        save("HIST_VOL_20_1d", hv, {"period": 20})
    except: pass
    # ULCER
    try:
        ui = np.full(n, np.nan)
        for i in range(13, n):
            peak = np.maximum.accumulate(c[i-13:i+1])
            dd = (c[i-13:i+1] - peak) / np.maximum(peak, 1e-9) * 100
            ui[i] = np.sqrt(np.mean(dd**2))
        save("ULCER_14_1d", ui, {"period": 14})
    except: pass
    # CHOPPINESS
    try:
        chop = np.full(n, np.nan)
        for i in range(13, n):
            tr_sum = np.sum(tr[i-13:i+1])
            hh = h[i-13:i+1].max(); ll = l[i-13:i+1].min()
            if hh > ll and tr_sum > 0:
                chop[i] = 100 * np.log10(tr_sum/(hh-ll)) / np.log10(14)
        save("CHOPPINESS_14_1d", chop, {"period": 14})
    except: pass
    # KELTNER
    try:
        e20 = ema(c, 20); atr14 = rma(tr, 14)
        save("KELTNER_UP_20_1d", e20 + 2 * atr14, {"period": 20, "atr_mult": 2})
        save("KELTNER_LOW_20_1d", e20 - 2 * atr14, {"period": 20, "atr_mult": 2})
    except: pass
    # DONCHIAN
    try:
        du = np.full(n, np.nan); dl = np.full(n, np.nan)
        for i in range(19, n):
            du[i] = h[i-19:i+1].max(); dl[i] = l[i-19:i+1].min()
        save("DONCHIAN_UP_20_1d", du, {"period": 20})
        save("DONCHIAN_LOW_20_1d", dl, {"period": 20})
    except: pass
    # OBV
    try:
        obv = np.zeros(n)
        for i in range(1, n):
            if c[i] > c[i-1]: obv[i] = obv[i-1] + v[i]
            elif c[i] < c[i-1]: obv[i] = obv[i-1] - v[i]
            else: obv[i] = obv[i-1]
        save("OBV_1d", obv)
    except: pass
    # ADL
    try:
        adl = np.zeros(n)
        for i in range(n):
            if h[i] > l[i]:
                mfm = ((c[i]-l[i]) - (h[i]-c[i])) / (h[i]-l[i])
                adl[i] = (adl[i-1] if i > 0 else 0) + mfm * v[i]
            else: adl[i] = adl[i-1] if i > 0 else 0
        save("ADL_1d", adl)
    except: pass
    # MFI
    try:
        tp = (h + l + c) / 3; mfi = np.full(n, np.nan)
        for i in range(14, n):
            pm = sum(tp[j]*v[j] for j in range(i-13, i+1) if tp[j] > tp[j-1])
            nm = sum(tp[j]*v[j] for j in range(i-13, i+1) if tp[j] < tp[j-1])
            if nm > 0: mfi[i] = 100 - 100/(1 + pm/nm)
            elif pm > 0: mfi[i] = 100
        save("MFI_14_1d", mfi, {"period": 14})
    except: pass
    # CMF_20
    try:
        cmf = np.full(n, np.nan)
        for i in range(19, n):
            num = 0; den = 0
            for j in range(i-19, i+1):
                if h[j] > l[j]:
                    num += ((c[j]-l[j])-(h[j]-c[j])) / (h[j]-l[j]) * v[j]
                den += v[j]
            if den > 0: cmf[i] = num / den
        save("CMF_20_1d", cmf, {"period": 20})
    except: pass
    # PVT
    try:
        pvt = np.zeros(n)
        for i in range(1, n):
            if c[i-1] > 0: pvt[i] = pvt[i-1] + v[i] * (c[i] - c[i-1]) / c[i-1]
            else: pvt[i] = pvt[i-1]
        save("PVT_1d", pvt)
    except: pass
    # VROC_14
    try:
        vroc = np.full(n, np.nan)
        for i in range(14, n):
            if v[i-14] > 0: vroc[i] = (v[i] - v[i-14]) / v[i-14] * 100
        save("VROC_14_1d", vroc, {"period": 14})
    except: pass
    # VOL_OSC
    try:
        v5 = sma(v, 5); v20 = sma(v, 20)
        save("VOL_OSC_5_20_1d", np.where(v20 > 0, (v5 - v20) / v20 * 100, np.nan), {"fast": 5, "slow": 20})
    except: pass
    # SWING HIGH/LOW
    try:
        sh = np.zeros(n); sl = np.zeros(n)
        for i in range(2, n-2):
            if h[i] == h[i-2:i+3].max(): sh[i] = 1
            if l[i] == l[i-2:i+3].min(): sl[i] = 1
        save("SWING_HIGH_1d", sh, {"window": 5})
        save("SWING_LOW_1d", sl, {"window": 5})
    except: pass
    # HH_HL
    try:
        hh = np.zeros(n); ll = np.zeros(n)
        for i in range(5, n):
            if h[i] > h[i-5] and l[i] > l[i-5]: hh[i] = 1
            if h[i] < h[i-5] and l[i] < l[i-5]: ll[i] = 1
        save("HH_HL_5_1d", hh, {"window": 5})
        save("LH_LL_5_1d", ll, {"window": 5})
    except: pass
    
    return result


def main():
    t0 = time.time()
    P("="*60)
    P("STAGE 02 — INDICATORS EXPANSION")
    P("="*60)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    P("\n[1] Load 200 stocks (top by Sortino)")
    try:
        stocks = cur.execute("SELECT symbol, instrument_id FROM risk_metrics_snapshots WHERE sortino > 0 ORDER BY sortino DESC LIMIT 200").fetchall()
    except: stocks = []
    if len(stocks) < 50:
        stocks = cur.execute("SELECT symbol, instrument_id FROM valuation_snapshots_v2 WHERE market_cap > 0 AND instrument_id IS NOT NULL ORDER BY market_cap DESC LIMIT 200").fetchall()
    P("  stocks: " + str(len(stocks)))
    ids = [s["instrument_id"] for s in stocks]
    sym_map = {s["instrument_id"]: s["symbol"] for s in stocks}

    P("\n[2] Check existing")
    existing = set()
    for r in cur.execute("SELECT instrument_id, calculation_key FROM indicator_calculation_runs"):
        existing.add((r[0], r[1]))
    P("  existing pairs: " + str(len(existing)))

    P("\n[3] Load 120-day history (window function)")
    hist = defaultdict(list)
    for bi in range(0, len(ids), 100):
        chunk = ids[bi:bi+100]
        iph = ",".join(["?"] * len(chunk))
        q = ("WITH ranked AS ("
             "SELECT instrument_id, source_date_raw, open_price, high_price, low_price, close_price, volume, "
             "ROW_NUMBER() OVER (PARTITION BY instrument_id ORDER BY source_date_raw DESC) as rn "
             "FROM market_history_records WHERE instrument_id IN (" + iph + ") AND volume > 0)"
             " SELECT instrument_id, source_date_raw, open_price, high_price, low_price, close_price, volume"
             " FROM ranked WHERE rn <= 120 ORDER BY instrument_id, source_date_raw")
        for r in cur.execute(q, chunk):
            hist[r["instrument_id"]].append((
                str(r["source_date_raw"]),
                float(r["open_price"] or 0),
                float(r["high_price"] or 0),
                float(r["low_price"] or 0),
                float(r["close_price"] or 0),
                float(r["volume"] or 0)))
        if (bi // 100 + 1) % 2 == 0:
            P("  " + str(min(bi+100, len(ids))) + "/" + str(len(ids)) + " (" + str(int(time.time()-t0)) + "s)")
    P("  loaded: " + str(len(hist)))

    P("\n[4] Compute indicators")
    INSERT = """INSERT INTO indicator_calculation_runs
        (instrument_id, symbol, reference_id, calculation_key, parameters_json,
         input_hash, result_json, calculated_at, quality_status)
        VALUES (?,?,?,?,?,?,?,?,'complete')"""
    ts_now = datetime.now().isoformat()
    added = 0; skipped = 0; batch = []; BS = 500

    for idx, (iid, rows) in enumerate(hist.items()):
        if len(rows) < 80: continue
        sym = sym_map.get(iid, "")
        dates = [r[0] for r in rows]
        opens = np.array([r[1] for r in rows], dtype=float)
        highs = np.array([r[2] for r in rows], dtype=float)
        lows = np.array([r[3] for r in rows], dtype=float)
        closes = np.array([r[4] for r in rows], dtype=float)
        vols = np.array([r[5] for r in rows], dtype=float)
        if closes[-1] <= 10: continue

        try:
            inds = compute_indicators(closes, highs, lows, opens, vols, dates)
        except Exception:
            continue

        chash = hashlib.sha256(",".join(f"{x:.4f}" for x in closes).encode()).hexdigest()
        for code, data in inds.items():
            if (iid, code) in existing:
                skipped += 1; continue
            try:
                batch.append((iid, sym, iid + ":" + code, code,
                              json.dumps(data["params"]), chash,
                              json.dumps(data["rows"], ensure_ascii=False), ts_now))
                added += 1
            except: pass

        if len(batch) >= BS:
            try:
                cur.executemany(INSERT, batch); con.commit(); batch = []
            except Exception as e:
                P("  insert err: " + str(e)[:80]); batch = []

        if (idx + 1) % 40 == 0:
            P("  " + str(idx+1) + "/" + str(len(hist)) + " added=" + str(added) + " skip=" + str(skipped) + " (" + str(int(time.time()-t0)) + "s)")

    if batch:
        try: cur.executemany(INSERT, batch); con.commit()
        except: pass

    P("\n[5] FINAL")
    P("  added: " + str(added))
    P("  skipped: " + str(skipped))
    n_total = cur.execute("SELECT COUNT(*) FROM indicator_calculation_runs").fetchone()[0]
    P("  indicator_calculation_runs total: " + str(n_total))

    P("\n  distribution top 25:")
    for r in cur.execute("SELECT SUBSTR(calculation_key,1,INSTR(calculation_key || '_','_')-1) as p, COUNT(*) FROM indicator_calculation_runs GROUP BY p ORDER BY 2 DESC LIMIT 25"):
        P("    " + str(r[1]).rjust(6) + "  " + str(r[0]))

    P("\n  elapsed: " + str(int(time.time()-t0)) + "s")
    con.close()
    P("\n✅ STAGE 02 EXPANSION COMPLETE")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
