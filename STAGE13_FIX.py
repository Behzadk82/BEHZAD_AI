#!/usr/bin/env python3
"""Stage 12-Fix (dates) + Stage 13 (Risk Metrics)"""
import sqlite3, json, sys, time
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/stage13")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)

# ── Persian digit conversion
PERSIAN_TO_LATIN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

def to_latin(s):
    return str(s).translate(PERSIAN_TO_LATIN)

def jalali_to_gregorian(jy, jm, jd):
    try:
        jy += 1595
        days = -355668 + (365 * jy) + ((jy // 33) * 8) + (((jy % 33) + 3) // 4) + jd
        if jm <= 6: days += (jm - 1) * 31
        else: days += ((jm - 7) * 30) + 186
        gy = 400 * (days // 146097); days %= 146097
        if days > 36524:
            gy += 100 * ((days - 1) // 36524); days = (days - 1) % 36524
            if days >= 365: days += 1
        gy += 4 * (days // 1461); days %= 1461
        if days > 365: gy += (days - 1) // 365; days = (days - 1) % 365
        gd = days + 1
        leap = (gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0)
        md = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        gm = 1
        while gm <= 12 and gd > md[gm - 1]:
            gd -= md[gm - 1]; gm += 1
        return (gy, gm, gd)
    except:
        return None

def parse_event_date(s):
    """Parse '1405-09-30' or '۱۴۰۵/۰۹/۳۰' → 'YYYYMMDD' Latin Gregorian"""
    if not s: return None
    s = to_latin(s)
    try:
        parts = s.replace("/", "-").split("-")
        if len(parts) < 3: return None
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
        if y > 1700:  # already Gregorian
            return f"{y:04d}{m:02d}{d:02d}"
        g = jalali_to_gregorian(y, m, d)
        if not g: return None
        gy, gm, gd = g
        return f"{gy:04d}{gm:02d}{gd:02d}"
    except:
        return None


def main():
    t0 = time.time()
    P("=" * 60)
    P("STAGE 12-FIX + STAGE 13 RISK — " + TS)
    P("=" * 60)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # ══════════════ PART 1: Fix Stage 12 dates
    P("\n[1] Fix event_calendar dates (Persian → Gregorian)")
    events = cur.execute("SELECT event_id, symbol, event_date, event_type FROM event_calendar").fetchall()
    P("  events: " + str(len(events)))

    # First check sample dates
    P("\n  sample event dates (before):")
    for e in events[:5]:
        P("    " + str(e["event_date"]) + "  " + str(e["symbol"]))

    # Update event dates
    fixed = 0
    for e in events:
        if not e["event_date"]: continue
        g = parse_event_date(e["event_date"])
        if g:
            cur.execute("UPDATE event_calendar SET event_date = ? WHERE event_id = ?", (g, e["event_id"]))
            fixed += 1
    con.commit()
    P("  fixed: " + str(fixed))

    P("\n  sample event dates (after):")
    for e in cur.execute("SELECT event_id, symbol, event_date, event_type FROM event_calendar LIMIT 5").fetchall():
        P("    " + str(e["event_date"]) + "  " + str(e["symbol"]))

    # ══════════════ PART 2: Recompute event impacts
    P("\n[2] Recompute event_impacts")
    cur.execute("DELETE FROM event_impacts")
    con.commit()

    events_dated = cur.execute("""
        SELECT event_id, symbol, event_date, event_type
        FROM event_calendar
        WHERE event_date IS NOT NULL AND length(event_date) = 8
          AND symbol IS NOT NULL AND symbol != ''
    """).fetchall()
    P("  events with valid Gregorian date: " + str(len(events_dated)))

    impacts = []
    skipped = {"no_before": 0, "no_after": 0, "no_symbol_data": 0, "bc_zero": 0}

    for ev in events_dated:
        sym = ev["symbol"]; ev_date = ev["event_date"]
        # Check symbol exists in history (fast check)
        try:
            before = cur.execute("""
                SELECT close_price, volume FROM market_history_records
                WHERE symbol = ? AND volume > 0 AND source_date_raw < ?
                ORDER BY source_date_raw DESC LIMIT 1
            """, (sym, ev_date)).fetchone()
            if not before:
                skipped["no_before"] += 1
                continue

            after = cur.execute("""
                SELECT source_date_raw, close_price, volume FROM market_history_records
                WHERE symbol = ? AND volume > 0 AND source_date_raw >= ?
                ORDER BY source_date_raw ASC LIMIT 5
            """, (sym, ev_date)).fetchall()
            if not after:
                skipped["no_after"] += 1
                continue

            bc = float(before["close_price"] or 0)
            bv = float(before["volume"] or 0)
            if bc <= 0:
                skipped["bc_zero"] += 1
                continue

            a1 = float(after[0]["close_price"] or 0)
            av1 = float(after[0]["volume"] or 0)
            a5 = float(after[-1]["close_price"] or 0)

            impacts.append((
                sym, ev_date, ev["event_type"], ev["event_id"],
                bc, a1, a5,
                round((a1 - bc)/bc*100, 3), round((a5 - bc)/bc*100, 3),
                bv, av1, round(av1/bv, 3) if bv > 0 else None,
                datetime.now().isoformat()
            ))
        except Exception:
            skipped["no_symbol_data"] += 1

    P("  impacts computed: " + str(len(impacts)))
    P("  skipped: " + str(skipped))

    if impacts:
        cur.executemany("""INSERT INTO event_impacts
            (symbol, event_date, event_type, event_id, price_before,
             price_after_1d, price_after_5d, ret_1d, ret_5d,
             volume_before, volume_after, vol_ratio, calculated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", impacts)
    con.commit()

    # ══════════════ PART 3: Stage 13 Risk tables
    P("\n[3] Create Stage 13 tables")
    cur.execute("""CREATE TABLE IF NOT EXISTS risk_metrics_snapshots (
        risk_id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_date TEXT, symbol TEXT, instrument_id TEXT,
        close_price REAL, daily_vol REAL, ann_vol_pct REAL,
        avg_ret_daily REAL, ann_ret_pct REAL,
        sharpe REAL, sortino REAL, calmar REAL,
        var_95_daily REAL, cvar_95_daily REAL,
        max_drawdown_pct REAL, max_dd_duration INTEGER,
        beta REAL, alpha_ann_pct REAL,
        skewness REAL, kurtosis REAL,
        upside_capture REAL, downside_capture REAL,
        n_days INTEGER, calculated_at TEXT)""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_rms_sym ON risk_metrics_snapshots(symbol)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_rms_sortino ON risk_metrics_snapshots(sortino DESC)")
    cur.execute("DELETE FROM risk_metrics_snapshots")
    con.commit()
    P("  risk_metrics_snapshots ready")

    # ══════════════ PART 4: Compute risk metrics
    P("\n[4] Load 250-day history")
    stocks = cur.execute("""
        SELECT h.instrument_id, MAX(i.symbol) as symbol
        FROM market_history_records h
        INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
        LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
        WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
          AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
          AND h.volume > 0
        GROUP BY h.instrument_id HAVING COUNT(*) >= 100
    """).fetchall()
    P("  stocks: " + str(len(stocks)))
    ids = [s["instrument_id"] for s in stocks]
    sym_map = {s["instrument_id"]: s["symbol"] for s in stocks}

    hist = defaultdict(list)  # iid → list of (date, close)
    for bi in range(0, len(ids), 100):
        chunk = ids[bi:bi+100]
        iph = ",".join(["?"] * len(chunk))
        for r in cur.execute("""
            SELECT instrument_id, source_date_raw as d, close_price
            FROM market_history_records
            WHERE instrument_id IN (""" + iph + """) AND volume > 0
              AND source_date_raw >= (
                SELECT source_date_raw FROM market_history_records h2
                WHERE h2.instrument_id = market_history_records.instrument_id AND h2.volume > 0
                ORDER BY h2.source_date_raw DESC LIMIT 1 OFFSET 249
              )
            ORDER BY instrument_id, source_date_raw
        """, chunk):
            hist[r["instrument_id"]].append((str(r["d"]), float(r["close_price"] or 0)))
        if (bi // 100 + 1) % 5 == 0:
            P("  " + str(min(bi+100, len(ids))) + "/" + str(len(ids)) + " (" + str(int(time.time()-t0)) + "s)")

    P("  loaded: " + str(len(hist)))

    # ══════════════ PART 5: Build market return series
    P("\n[5] Market return series (equal-weight)")
    daily_returns_by_date = defaultdict(list)
    stock_returns = {}  # iid → dict(date → return)

    for iid, rows in hist.items():
        if len(rows) < 30: continue
        rets = {}
        for i in range(1, len(rows)):
            d = rows[i][0]; c = rows[i][1]; pc = rows[i-1][1]
            if pc > 0 and c > 0:
                r = (c - pc) / pc
                if abs(r) < 0.5:  # skip outliers
                    rets[d] = r
                    daily_returns_by_date[d].append(r)
        if rets:
            stock_returns[iid] = rets

    market_ret = {d: float(np.mean(rs)) for d, rs in daily_returns_by_date.items() if len(rs) >= 50}
    P("  market dates: " + str(len(market_ret)))
    mkt_rets = np.array(list(market_ret.values()))
    mkt_var = float(np.var(mkt_rets)) if len(mkt_rets) > 0 else 1e-9
    mkt_ann_ret = float(np.mean(mkt_rets) * 252) if len(mkt_rets) > 0 else 0
    P("  market var: " + format(mkt_var, ".6f") + "  ann_ret: " + format(mkt_ann_ret*100, ".2f") + "%")

    # ══════════════ PART 6: Compute risk metrics
    P("\n[6] Compute risk metrics per stock")
    ts_now = datetime.now().isoformat()
    today = datetime.now().strftime("%Y-%m-%d")
    risk_rows = []

    for iid, rows in hist.items():
        sym = sym_map.get(iid, "")
        rets = stock_returns.get(iid, {})
        if len(rets) < 50: continue

        # Price series and returns
        closes = np.array([r[1] for r in rows])
        dates = [r[0] for r in rows]
        dates_d = dict(zip(dates, closes))
        common_dates = sorted(set(rets.keys()) & set(market_ret.keys()))
        if len(common_dates) < 30: continue

        sr = np.array([rets[d] for d in common_dates])
        mr = np.array([market_ret[d] for d in common_dates])

        daily_vol = float(np.std(sr))
        ann_vol = daily_vol * np.sqrt(252)
        avg_ret = float(np.mean(sr))
        ann_ret = avg_ret * 252

        sharpe = (ann_ret / ann_vol) if ann_vol > 0 else 0
        downside = sr[sr < 0]
        dd_std = float(np.std(downside)) if len(downside) > 2 else daily_vol
        sortino = (ann_ret / (dd_std * np.sqrt(252))) if dd_std > 0 else 0

        var_95 = float(np.percentile(sr, 5))
        cvar_arr = sr[sr <= var_95]
        cvar_95 = float(np.mean(cvar_arr)) if len(cvar_arr) > 0 else var_95

        # Max drawdown on close prices
        running_max = np.maximum.accumulate(closes)
        drawdowns = (closes - running_max) / running_max
        mdd = float(drawdowns.min()) if len(drawdowns) > 0 else 0
        # duration
        peak_idx = int(np.argmax(drawdowns == mdd))
        mdd_dur = peak_idx  # simplified

        calmar = (ann_ret / abs(mdd)) if mdd < 0 else 0

        # Beta
        cov = float(np.cov(sr, mr)[0, 1]) if len(sr) > 2 else 0
        beta = (cov / mkt_var) if mkt_var > 0 else 0
        alpha_ann = (ann_ret - beta * mkt_ann_ret) * 100

        # Skewness, kurtosis
        if len(sr) > 3:
            skew = float(((sr - sr.mean())**3).mean() / (sr.std()**3 + 1e-12))
            kurt = float(((sr - sr.mean())**4).mean() / (sr.std()**4 + 1e-12)) - 3
        else:
            skew = kurt = 0

        # Up/down capture
        up_mask = mr > 0
        down_mask = mr < 0
        up_cap = float(sr[up_mask].mean() / mr[up_mask].mean()) if up_mask.sum() > 5 and mr[up_mask].mean() != 0 else 1
        down_cap = float(sr[down_mask].mean() / mr[down_mask].mean()) if down_mask.sum() > 5 and mr[down_mask].mean() != 0 else 1

        last_close = float(closes[-1])
        risk_rows.append((
            today, sym, iid, last_close,
            round(daily_vol, 6), round(ann_vol * 100, 2),
            round(avg_ret, 6), round(ann_ret * 100, 2),
            round(sharpe, 3), round(sortino, 3), round(calmar, 3),
            round(var_95, 5), round(cvar_95, 5),
            round(mdd * 100, 2), mdd_dur,
            round(beta, 3), round(alpha_ann, 2),
            round(skew, 3), round(kurt, 3),
            round(up_cap, 3), round(down_cap, 3),
            len(sr), ts_now
        ))

    P("  computed: " + str(len(risk_rows)))

    if risk_rows:
        cur.executemany("""INSERT INTO risk_metrics_snapshots
            (snapshot_date, symbol, instrument_id, close_price,
             daily_vol, ann_vol_pct, avg_ret_daily, ann_ret_pct,
             sharpe, sortino, calmar, var_95_daily, cvar_95_daily,
             max_drawdown_pct, max_dd_duration, beta, alpha_ann_pct,
             skewness, kurtosis, upside_capture, downside_capture,
             n_days, calculated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", risk_rows)
    con.commit()

    # ══════════════ PART 7: FINAL REPORT
    P("\n" + "=" * 60)
    P("FINAL SUMMARY")
    P("=" * 60)

    n_imp = cur.execute("SELECT COUNT(*) FROM event_impacts").fetchone()[0]
    n_risk = cur.execute("SELECT COUNT(*) FROM risk_metrics_snapshots").fetchone()[0]
    P("  event_impacts:         " + str(n_imp))
    P("  risk_metrics:          " + str(n_risk))

    if n_imp > 0:
        P("\n  impact stats by event type:")
        for r in cur.execute("""
            SELECT event_type, COUNT(*) as n,
                   ROUND(AVG(ret_1d), 2) as a1,
                   ROUND(AVG(ret_5d), 2) as a5,
                   ROUND(AVG(vol_ratio), 2) as vr
            FROM event_impacts GROUP BY event_type
            ORDER BY COUNT(*) DESC LIMIT 8
        """):
            P("    " + str(r["event_type"]).ljust(22) + " n=" + str(r["n"]).rjust(4) +
              "  1d=" + format(r["a1"], "+.2f") + "%  5d=" + format(r["a5"], "+.2f") + "%  vol=" + format(r["vr"], ".2f") + "x")

    if n_risk > 0:
        P("\n  top 10 by Sortino (best risk-adjusted):")
        for r in cur.execute("SELECT symbol, sortino, sharpe, ann_vol_pct, max_drawdown_pct FROM risk_metrics_snapshots ORDER BY sortino DESC LIMIT 10"):
            P("    " + str(r["symbol"]).ljust(14) + "  sortino=" + format(r["sortino"], ".2f") +
              "  sharpe=" + format(r["sharpe"], ".2f") +
              "  vol=" + format(r["ann_vol_pct"], ".1f") + "%" +
              "  mdd=" + format(r["max_drawdown_pct"], ".1f") + "%")

        P("\n  top 10 by lowest volatility:")
        for r in cur.execute("SELECT symbol, ann_vol_pct, sharpe, max_drawdown_pct FROM risk_metrics_snapshots ORDER BY ann_vol_pct ASC LIMIT 10"):
            P("    " + str(r["symbol"]).ljust(14) + "  vol=" + format(r["ann_vol_pct"], ".1f") + "%" +
              "  sharpe=" + format(r["sharpe"], ".2f") +
              "  mdd=" + format(r["max_drawdown_pct"], ".1f") + "%")

        P("\n  worst VaR (highest daily loss):")
        for r in cur.execute("SELECT symbol, var_95_daily, cvar_95_daily FROM risk_metrics_snapshots ORDER BY var_95_daily ASC LIMIT 10"):
            P("    " + str(r["symbol"]).ljust(14) + "  VaR95=" + format(r["var_95_daily"]*100, ".2f") + "%" +
              "  CVaR=" + format(r["cvar_95_daily"]*100, ".2f") + "%")

    # JSON export
    jdir = OUT / "dashboards"
    jdir.mkdir(exist_ok=True)
    for sql, fn in [
        ("SELECT * FROM risk_metrics_snapshots ORDER BY sortino DESC LIMIT 100", "01_risk_top_sortino.json"),
        ("SELECT * FROM risk_metrics_snapshots ORDER BY ann_vol_pct ASC LIMIT 100", "02_low_vol.json"),
        ("SELECT * FROM risk_metrics_snapshots ORDER BY max_drawdown_pct DESC LIMIT 100", "03_high_drawdown.json"),
        ("SELECT * FROM event_impacts ORDER BY ABS(ret_1d) DESC LIMIT 100", "04_top_event_impacts.json"),
        ("SELECT event_type, COUNT(*) as n, AVG(ret_1d) as a1, AVG(ret_5d) as a5 FROM event_impacts GROUP BY event_type", "05_event_type_stats.json"),
    ]:
        rows = [dict(r) for r in cur.execute(sql).fetchall()]
        (jdir / fn).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))

    P("\n  JSON: " + str(jdir))
    P("  elapsed: " + str(int(time.time() - t0)) + "s")

    con.close()
    P("\n✅ STAGE 13 COMPLETE (with Stage 12 fix)")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
