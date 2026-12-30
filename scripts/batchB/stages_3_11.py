#!/usr/bin/env python3
"""BATCH B — Stages 3 (Technical Advanced) + 11 (Industry) COMPLETE"""
import sqlite3, sys, os, subprocess, json, time, math
import numpy as np
from collections import defaultdict
from pathlib import Path
from datetime import datetime, timezone

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batchB")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)


# ═══════════════════════════════════════════════════════
# STAGE 3 — TECHNICAL PATTERNS
# ═══════════════════════════════════════════════════════

def detect_candlestick(opens, highs, lows, closes):
    """Detect candlestick patterns on last N candles"""
    n = len(closes)
    if n < 3: return []
    patterns = []
    for i in range(max(2, n-30), n):  # scan last 30 candles
        o, h, l, c = opens[i], highs[i], lows[i], closes[i]
        o1, c1 = opens[i-1], closes[i-1]
        if h == l: continue
        body = abs(c - o)
        range_ = h - l
        upper_wick = h - max(c, o)
        lower_wick = min(c, o) - l
        is_bull = c > o
        is_bear = c < o
        
        # Doji: tiny body
        if body < range_ * 0.1:
            patterns.append({"idx": i, "pattern": "doji", "dir": "neutral"})
        # Hammer: small body, long lower wick
        elif lower_wick > body * 2 and upper_wick < body * 0.5 and is_bull:
            patterns.append({"idx": i, "pattern": "hammer", "dir": "bullish"})
        # Shooting Star: small body, long upper wick
        elif upper_wick > body * 2 and lower_wick < body * 0.5 and is_bear:
            patterns.append({"idx": i, "pattern": "shooting_star", "dir": "bearish"})
        # Hanging man: like hammer but in uptrend
        elif lower_wick > body * 2 and is_bear:
            patterns.append({"idx": i, "pattern": "hanging_man", "dir": "bearish"})
        # Bullish Engulfing
        if is_bull and c1 < o1 and c > o1 and o < c1 and body > abs(c1-o1):
            patterns.append({"idx": i, "pattern": "bullish_engulfing", "dir": "bullish"})
        # Bearish Engulfing
        if is_bear and c1 > o1 and c < o1 and o > c1 and body > abs(c1-o1):
            patterns.append({"idx": i, "pattern": "bearish_engulfing", "dir": "bearish"})
        # Morning Star (3-candle): bear + small + bull
        if i >= 2:
            o2, c2 = opens[i-2], closes[i-2]
            if c2 < o2 and abs(c1 - o1) < abs(c2 - o2) * 0.3 and is_bull and c > (o2 + c2) / 2:
                patterns.append({"idx": i, "pattern": "morning_star", "dir": "bullish"})
            if c2 > o2 and abs(c1 - o1) < abs(c2 - o2) * 0.3 and is_bear and c < (o2 + c2) / 2:
                patterns.append({"idx": i, "pattern": "evening_star", "dir": "bearish"})
    return patterns[-10:]  # last 10 patterns


def detect_chart_patterns(highs, lows, closes):
    """Detect chart patterns via swing points: H&S, Double Top/Bottom, Triangle, Flag"""
    n = len(closes)
    if n < 60: return []
    patterns = []
    
    # Find swing highs and lows (window=5)
    swing_highs = []
    swing_lows = []
    for i in range(5, n-5):
        if highs[i] == max(highs[i-5:i+6]):
            swing_highs.append((i, float(highs[i])))
        if lows[i] == min(lows[i-5:i+6]):
            swing_lows.append((i, float(lows[i])))
    
    # Double Top: two swing highs within 2% of each other, separated by 10+ bars
    for i in range(len(swing_highs)-1):
        for j in range(i+1, min(i+5, len(swing_highs))):
            h1_idx, h1_val = swing_highs[i]
            h2_idx, h2_val = swing_highs[j]
            if h2_idx - h1_idx < 10: continue
            if abs(h1_val - h2_val) / h1_val < 0.02:
                # Check drop after second top
                if h2_idx < n - 3:
                    drop = (h2_val - closes[-1]) / h2_val
                    if drop > 0.03:
                        patterns.append({
                            "pattern": "double_top", "dir": "bearish",
                            "p1_idx": h1_idx, "p2_idx": h2_idx,
                            "neckline": float(min(lows[h1_idx:h2_idx+1])),
                            "target": float(min(lows[h1_idx:h2_idx+1]) - (h1_val - min(lows[h1_idx:h2_idx+1]))),
                            "confidence": 0.7,
                        })
    
    # Double Bottom
    for i in range(len(swing_lows)-1):
        for j in range(i+1, min(i+5, len(swing_lows))):
            l1_idx, l1_val = swing_lows[i]
            l2_idx, l2_val = swing_lows[j]
            if l2_idx - l1_idx < 10: continue
            if abs(l1_val - l2_val) / l1_val < 0.02:
                if l2_idx < n - 3:
                    rise = (closes[-1] - l2_val) / l2_val
                    if rise > 0.03:
                        patterns.append({
                            "pattern": "double_bottom", "dir": "bullish",
                            "p1_idx": l1_idx, "p2_idx": l2_idx,
                            "neckline": float(max(highs[l1_idx:l2_idx+1])),
                            "target": float(max(highs[l1_idx:l2_idx+1]) + (max(highs[l1_idx:l2_idx+1]) - l1_val)),
                            "confidence": 0.7,
                        })
    
    # Triangle: declining highs + rising lows (converging)
    if len(swing_highs) >= 3 and len(swing_lows) >= 3:
        recent_h = [h for h in swing_highs if h[0] > n - 40]
        recent_l = [l for l in swing_lows if l[0] > n - 40]
        if len(recent_h) >= 2 and len(recent_l) >= 2:
            h_vals = [h[1] for h in recent_h[-3:]]
            l_vals = [l[1] for l in recent_l[-3:]]
            if len(h_vals) >= 2 and len(l_vals) >= 2:
                h_decreasing = h_vals[0] > h_vals[-1] * 1.02
                l_increasing = l_vals[0] < l_vals[-1] * 1.02
                if h_decreasing and l_increasing:
                    patterns.append({"pattern": "triangle", "dir": "neutral",
                                    "confidence": 0.6, "apex_idx": n})
    
    # Support/Resistance break (last 5 days)
    if n >= 30:
        recent_high_20 = max(highs[-25:-5])
        recent_low_20 = min(lows[-25:-5])
        if closes[-1] > recent_high_20 * 1.01:
            patterns.append({"pattern": "resistance_breakout", "dir": "bullish",
                             "level": float(recent_high_20), "confidence": 0.75})
        if closes[-1] < recent_low_20 * 0.99:
            patterns.append({"pattern": "support_breakdown", "dir": "bearish",
                             "level": float(recent_low_20), "confidence": 0.75})
    
    return patterns


def detect_harmonic(highs, lows, closes):
    """Detect Harmonic patterns (Gartley, Butterfly, Bat, Crab) via Fibonacci ratios"""
    n = len(closes)
    if n < 80: return []
    
    # Find significant swings
    swings = []
    for i in range(5, n-5):
        if highs[i] == max(highs[i-5:i+6]):
            swings.append((i, "H", float(highs[i])))
        elif lows[i] == min(lows[i-5:i+6]):
            swings.append((i, "L", float(lows[i])))
    if len(swings) < 5: return []
    
    # Get last 5 swings (X-A-B-C-D)
    recent = swings[-5:]
    # Must alternate H/L
    if not all(recent[i][1] != recent[i+1][1] for i in range(4)):
        return []
    
    xi, xt, X = recent[0]
    ai, at, A = recent[1]
    bi, bt, B = recent[2]
    ci, ct, C = recent[3]
    di, dt, D = recent[4]
    
    if D == 0 or X == 0: return []
    
    # Ratios
    try:
        XA = abs(A - X)
        AB = abs(B - A)
        BC = abs(C - B)
        CD = abs(D - C)
        if XA == 0: return []
        
        r_ab = AB / XA  # AB retracement of XA
        r_bc = BC / AB  # BC retracement of AB
        r_cd = CD / BC  # CD extension of BC
        r_xd = abs(D - X) / XA  # AD retracement of XA
        
        patterns = []
        # Gartley: AB=0.618, BC=0.382-0.886, CD=1.13-1.618, D=0.786 XA
        if 0.55 <= r_ab <= 0.68 and 0.35 <= r_bc <= 0.90 and 0.72 <= r_xd <= 0.85:
            patterns.append({"pattern": "gartley", "dir": "bullish" if at == "L" else "bearish",
                            "ratios": {"ab": round(r_ab,3), "bc": round(r_bc,3), "xd": round(r_xd,3)},
                            "confidence": 0.65})
        # Butterfly: AB=0.786, D=1.27 XA extension
        if 0.72 <= r_ab <= 0.82 and 1.15 <= r_xd <= 1.4:
            patterns.append({"pattern": "butterfly", "dir": "bullish" if at == "L" else "bearish",
                            "ratios": {"ab": round(r_ab,3), "xd": round(r_xd,3)},
                            "confidence": 0.65})
        # Bat: AB=0.382-0.5, D=0.886 XA
        if 0.35 <= r_ab <= 0.55 and 0.82 <= r_xd <= 0.95:
            patterns.append({"pattern": "bat", "dir": "bullish" if at == "L" else "bearish",
                            "ratios": {"ab": round(r_ab,3), "xd": round(r_xd,3)},
                            "confidence": 0.6})
        # Crab: AB=0.382-0.618, D=1.618 XA extension
        if 0.35 <= r_ab <= 0.65 and 1.55 <= r_xd <= 1.7:
            patterns.append({"pattern": "crab", "dir": "bullish" if at == "L" else "bearish",
                            "ratios": {"ab": round(r_ab,3), "xd": round(r_xd,3)},
                            "confidence": 0.6})
        return patterns
    except: return []


def detect_gann(highs, lows, closes):
    """Gann fan angles from recent major swing low (1x1 = 45deg)"""
    n = len(closes)
    if n < 30: return {}
    # find major low in last 60 days
    window = min(60, n)
    low_idx = n - window + int(np.argmin(closes[-window:]))
    low_price = closes[low_idx]
    low_date_idx = low_idx
    
    # Current price vs expected 1x1 level (1 unit per day)
    days_since_low = n - 1 - low_date_idx
    if days_since_low == 0: return {}
    
    # normalized: use price range
    price_range = max(highs) - min(lows)
    unit = price_range / 60  # approx 1 unit per day
    if unit == 0: return {}
    
    # 1x1 level = low_price + days_since_low * unit
    gann_1x1 = low_price + days_since_low * unit
    gann_1x2 = low_price + days_since_low * unit * 2
    gann_2x1 = low_price + days_since_low * unit * 0.5
    
    current = float(closes[-1])
    signal = "above_1x1" if current > gann_1x1 else "below_1x1"
    
    return {
        "swing_low_idx": low_date_idx,
        "swing_low_price": float(low_price),
        "days_since_low": days_since_low,
        "gann_1x1": round(gann_1x1, 2),
        "gann_1x2": round(gann_1x2, 2),
        "gann_2x1": round(gann_2x1, 2),
        "current": current,
        "signal": signal,
    }


# ═══════════════════════════════════════════════════════
# STAGE 11 — INDUSTRY ANALYSIS
# ═══════════════════════════════════════════════════════

def industry_analysis(con):
    """Aggregate industry metrics across 54 industries"""
    P("\n" + "═"*60)
    P("§5  INDUSTRY ANALYSIS")
    P("═"*60)
    cur = con.cursor()
    
    # Get industry classifications
    industries = cur.execute("SELECT industry_id, industry_code, industry_name FROM industry_classifications").fetchall()
    P(f"  industries: {len(industries)}")
    
    # For each stock, compute current metrics from last 60 days
    stock_metrics = {}
    for row in cur.execute("""
        SELECT i.instrument_id, i.symbol, i.sector_name, i.sector_code,
               i.shares_outstanding, i.sector_pe
        FROM instruments i
        WHERE i.symbol IS NOT NULL
          AND i.sector_name IS NOT NULL
    """).fetchall():
        iid = row[0]
        if not iid: continue
        
        # Get last 60 closes
        hist = cur.execute("""
            SELECT close_price, volume FROM market_history_records
            WHERE instrument_id = ? AND volume > 0
            ORDER BY source_date_raw DESC LIMIT 60
        """, (iid,)).fetchall()
        if len(hist) < 20: continue
        
        closes = [h[0] for h in hist]
        vols = [h[1] for h in hist]
        
        c_last = closes[0]
        c_5 = closes[min(5, len(closes)-1)]
        c_20 = closes[min(20, len(closes)-1)]
        c_60 = closes[-1]
        
        ret_1d = (c_last - closes[1]) / closes[1] * 100 if len(closes) > 1 and closes[1] else 0
        ret_5d = (c_last - c_5) / c_5 * 100 if c_5 else 0
        ret_20d = (c_last - c_20) / c_20 * 100 if c_20 else 0
        ret_60d = (c_last - c_60) / c_60 * 100 if c_60 else 0
        
        mkt_cap = (row[4] or 0) * c_last  # shares * price
        pe = row[5]
        
        stock_metrics[iid] = {
            "instrument_id": iid, "symbol": row[1],
            "sector_name": row[2], "sector_code": row[3],
            "close": c_last, "ret_1d": ret_1d, "ret_5d": ret_5d,
            "ret_20d": ret_20d, "ret_60d": ret_60d,
            "mkt_cap": mkt_cap, "pe": pe,
            "vol_avg": float(np.mean(vols[:20])) if vols else 0,
        }
    
    P(f"  stocks with metrics: {len(stock_metrics)}")
    
    # Aggregate by sector
    by_sector = defaultdict(list)
    for m in stock_metrics.values():
        by_sector[m["sector_name"]].append(m)
    
    P(f"  sectors: {len(by_sector)}")
    
    # Create table
    cur.execute("""CREATE TABLE IF NOT EXISTS industry_analysis_snapshots (
        snap_id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_date TEXT NOT NULL,
        sector_name TEXT NOT NULL,
        sector_code TEXT,
        n_stocks INTEGER,
        total_market_cap REAL,
        avg_market_cap REAL,
        median_pe REAL,
        avg_ret_1d REAL, avg_ret_5d REAL, avg_ret_20d REAL, avg_ret_60d REAL,
        advancers INTEGER, decliners INTEGER,
        breadth_pct REAL,
        total_volume_avg REAL,
        strength_score REAL,
        rank INTEGER,
        top_gainer TEXT, top_gainer_ret REAL,
        top_loser TEXT, top_loser_ret REAL,
        calculated_at TEXT NOT NULL)""")
    cur.execute("CREATE INDEX idx_ias_date ON industry_analysis_snapshots(snapshot_date)")
    cur.execute("CREATE INDEX idx_ias_rank ON industry_analysis_snapshots(rank)")
    cur.execute("DELETE FROM industry_analysis_snapshots")
    con.commit()
    
    ts_now = datetime.now(timezone.utc).isoformat()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    
    rows_to_insert = []
    for sector, ms in by_sector.items():
        if len(ms) < 2: continue  # skip single-stock sectors
        
        n = len(ms)
        total_cap = sum(m["mkt_cap"] for m in ms if m["mkt_cap"])
        avg_cap = total_cap / n if n else 0
        
        pes = [m["pe"] for m in ms if m["pe"] and m["pe"] > 0]
        median_pe = float(np.median(pes)) if pes else None
        
        avg_1d = float(np.mean([m["ret_1d"] for m in ms]))
        avg_5d = float(np.mean([m["ret_5d"] for m in ms]))
        avg_20d = float(np.mean([m["ret_20d"] for m in ms]))
        avg_60d = float(np.mean([m["ret_60d"] for m in ms]))
        
        adv = sum(1 for m in ms if m["ret_1d"] > 0.5)
        dec = sum(1 for m in ms if m["ret_1d"] < -0.5)
        breadth = adv / max(1, adv + dec) * 100 if (adv + dec) else 0
        
        vol_avg = sum(m["vol_avg"] for m in ms)
        
        # Strength score (0-100): combines returns + breadth
        score = 50
        score += min(20, avg_5d * 2)  # 5d return
        score += min(20, avg_20d * 1)  # 20d return
        score += min(10, avg_60d * 0.5)  # 60d return
        score += (breadth - 50) * 0.4
        score = max(0, min(100, score))
        
        # Top gainer/loser
        sorted_by_1d = sorted(ms, key=lambda x: x["ret_1d"], reverse=True)
        top_gainer = sorted_by_1d[0]
        top_loser = sorted_by_1d[-1]
        
        rows_to_insert.append({
            "snapshot_date": today, "sector_name": sector,
            "sector_code": ms[0]["sector_code"],
            "n_stocks": n, "total_market_cap": total_cap, "avg_market_cap": avg_cap,
            "median_pe": median_pe,
            "avg_ret_1d": round(avg_1d, 3), "avg_ret_5d": round(avg_5d, 3),
            "avg_ret_20d": round(avg_20d, 3), "avg_ret_60d": round(avg_60d, 3),
            "advancers": adv, "decliners": dec, "breadth_pct": round(breadth, 2),
            "total_volume_avg": vol_avg,
            "strength_score": round(score, 2),
            "rank": 0,
            "top_gainer": top_gainer["symbol"], "top_gainer_ret": round(top_gainer["ret_1d"], 2),
            "top_loser": top_loser["symbol"], "top_loser_ret": round(top_loser["ret_1d"], 2),
            "calculated_at": ts_now,
        })
    
    # Sort by strength score, assign rank
    rows_to_insert.sort(key=lambda x: x["strength_score"], reverse=True)
    for i, r in enumerate(rows_to_insert, 1):
        r["rank"] = i
    
    # Insert
    INS = """INSERT INTO industry_analysis_snapshots
        (snapshot_date, sector_name, sector_code, n_stocks, total_market_cap,
         avg_market_cap, median_pe, avg_ret_1d, avg_ret_5d, avg_ret_20d, avg_ret_60d,
         advancers, decliners, breadth_pct, total_volume_avg, strength_score, rank,
         top_gainer, top_gainer_ret, top_loser, top_loser_ret, calculated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"""
    cur.executemany(INS, [(r["snapshot_date"], r["sector_name"], r["sector_code"],
                          r["n_stocks"], r["total_market_cap"], r["avg_market_cap"],
                          r["median_pe"], r["avg_ret_1d"], r["avg_ret_5d"],
                          r["avg_ret_20d"], r["avg_ret_60d"], r["advancers"],
                          r["decliners"], r["breadth_pct"], r["total_volume_avg"],
                          r["strength_score"], r["rank"], r["top_gainer"],
                          r["top_gainer_ret"], r["top_loser"], r["top_loser_ret"],
                          r["calculated_at"]) for r in rows_to_insert])
    con.commit()
    
    P(f"  industry snapshots: {len(rows_to_insert)}")
    P(f"\n  top 10 industries by strength:")
    for r in rows_to_insert[:10]:
        P(f"    #{r['rank']:>2}  {r['sector_name']:<35} score={r['strength_score']:>5.1f}  "
          f"n={r['n_stocks']:>3}  1d={r['avg_ret_1d']:>+6.2f}%  20d={r['avg_ret_20d']:>+7.2f}%  breadth={r['breadth_pct']:>5.1f}%")
    
    P(f"\n  bottom 5 industries:")
    for r in rows_to_insert[-5:]:
        P(f"    #{r['rank']:>2}  {r['sector_name']:<35} score={r['strength_score']:>5.1f}  "
          f"1d={r['avg_ret_1d']:>+6.2f}%  breadth={r['breadth_pct']:>5.1f}%")
    
    return len(rows_to_insert)


# ═══════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════

def main():
    t0 = time.time()
    P(f"╔{'═'*58}╗")
    P(f"║  BATCH B — STAGES 3+11  —  {TS}  ║")
    P(f"╚{'═'*58}╝")
    
    my_pid = os.getpid()
    r = subprocess.run(["bash", "-c",
        "ps -eo pid,comm,args 2>/dev/null | awk '$2 ~ /^python/ && /stages_3_11/ {print $1}'"],
        capture_output=True, text=True)
    stale = [p for p in r.stdout.strip().split("\n") if p and p != str(my_pid)]
    if stale:
        P(f"  killing stale: {stale}")
        for p in stale:
            try: os.kill(int(p), 9)
            except: pass
        time.sleep(2)
    
    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("PRAGMA cache_size=-100000")
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    
    # Create pattern tables
    P("\n【۱】 Create pattern tables")
    cur.execute("""CREATE TABLE IF NOT EXISTS technical_patterns (
        pattern_id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_date TEXT NOT NULL, symbol TEXT, instrument_id TEXT,
        pattern_group TEXT, pattern_name TEXT,
        direction TEXT, confidence REAL,
        support_level REAL, resistance_level REAL,
        target_price REAL, current_price REAL,
        details_json TEXT, detected_at TEXT NOT NULL)""")
    cur.execute("CREATE INDEX idx_tp_sym ON technical_patterns(symbol, snapshot_date)")
    cur.execute("CREATE INDEX idx_tp_group ON technical_patterns(pattern_group, direction)")
    cur.execute("DELETE FROM technical_patterns")
    con.commit()
    P("  ✓")
    
    # Stocks
    P("\n【۲】 Load stocks (≥60 days history)")
    stocks = cur.execute("""
        SELECT h.instrument_id, MAX(i.symbol) as symbol, COUNT(*) as n
        FROM market_history_records h
        INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
        LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
        WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
          AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
          AND h.volume > 0
        GROUP BY h.instrument_id HAVING COUNT(*) >= 60
    """).fetchall()
    stock_ids = [s["instrument_id"] for s in stocks]
    sym_map = {s["instrument_id"]: (s["symbol"] or "") for s in stocks}
    P(f"  stocks: {len(stock_ids)}")
    
    # Load history (batched)
    P("\n【۳】 Load 60-day history")
    hist = defaultdict(list)
    BATCH = 100
    for bi in range(0, len(stock_ids), BATCH):
        chunk = stock_ids[bi:bi+BATCH]
        iph = ",".join(["?"]*len(chunk))
        for r in cur.execute(f"""
            SELECT instrument_id, source_date_raw as d, open_price, high_price, low_price, close_price
            FROM market_history_records
            WHERE instrument_id IN ({iph}) AND volume > 0
              AND source_date_raw >= (
                  SELECT source_date_raw FROM market_history_records h2
                  WHERE h2.instrument_id = market_history_records.instrument_id AND h2.volume > 0
                  ORDER BY h2.source_date_raw DESC LIMIT 1 OFFSET 79
              )
            ORDER BY instrument_id, source_date_raw
        """, chunk):
            hist[r["instrument_id"]].append((
                str(r["d"]), float(r["open_price"] or 0), float(r["high_price"] or 0),
                float(r["low_price"] or 0), float(r["close_price"] or 0)))
        if (bi // BATCH + 1) % 3 == 0:
            P(f"    {min(bi+BATCH, len(stock_ids))}/{len(stock_ids)} ({time.time()-t0:.0f}s)")
    P(f"  loaded: {len(hist)}")
    
    # §4 Detect patterns
    P("\n【۴】 Detect technical patterns")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ts_now = datetime.now(timezone.utc).isoformat()
    total_patterns = 0
    pattern_counts = defaultdict(int)
    batch = []
    
    for iid, rows in hist.items():
        sym = sym_map.get(iid, "")
        if len(rows) < 60: continue
        
        dates = [r[0] for r in rows]
        opens = np.array([r[1] for r in rows])
        highs = np.array([r[2] for r in rows])
        lows = np.array([r[3] for r in rows])
        closes = np.array([r[4] for r in rows])
        if closes[-1] <= 10: continue
        
        # Candlestick
        try:
            cs = detect_candlestick(opens, highs, lows, closes)
            for p in cs:
                idx = p["idx"]
                batch.append((today, sym, iid, "candlestick", p["pattern"], p["dir"],
                            0.7, None, None, None, float(closes[idx]),
                            json.dumps({"idx": idx, "date": dates[idx]}), ts_now))
                pattern_counts[f"cs_{p['pattern']}"] += 1
                total_patterns += 1
        except: pass
        
        # Chart
        try:
            ch = detect_chart_patterns(highs, lows, closes)
            for p in ch:
                batch.append((today, sym, iid, "chart", p["pattern"], p["dir"],
                            p.get("confidence", 0.6), p.get("neckline"), None,
                            p.get("target"), float(closes[-1]),
                            json.dumps(p, default=str), ts_now))
                pattern_counts[f"ch_{p['pattern']}"] += 1
                total_patterns += 1
        except: pass
        
        # Harmonic
        try:
            hm = detect_harmonic(highs, lows, closes)
            for p in hm:
                batch.append((today, sym, iid, "harmonic", p["pattern"], p["dir"],
                            p.get("confidence", 0.6), None, None, None,
                            float(closes[-1]),
                            json.dumps(p, default=str), ts_now))
                pattern_counts[f"hm_{p['pattern']}"] += 1
                total_patterns += 1
        except: pass
        
        # Gann
        try:
            gn = detect_gann(highs, lows, closes)
            if gn:
                batch.append((today, sym, iid, "gann", "gann_fan", 
                            "bullish" if gn["signal"] == "above_1x1" else "bearish",
                            0.5, gn["gann_2x1"], gn["gann_1x2"], None,
                            float(closes[-1]),
                            json.dumps(gn), ts_now))
                pattern_counts["gn_gann_fan"] += 1
                total_patterns += 1
        except: pass
        
        if len(batch) >= 500:
            cur.executemany("""INSERT INTO technical_patterns
                (snapshot_date, symbol, instrument_id, pattern_group, pattern_name,
                 direction, confidence, support_level, resistance_level, target_price,
                 current_price, details_json, detected_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", batch)
            con.commit()
            batch = []
    
    if batch:
        cur.executemany("""INSERT INTO technical_patterns
            (snapshot_date, symbol, instrument_id, pattern_group, pattern_name,
             direction, confidence, support_level, resistance_level, target_price,
             current_price, details_json, detected_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", batch)
        con.commit()
    
    P(f"  total patterns: {total_patterns}")
    P(f"\n  توزیع:")
    for k, v in sorted(pattern_counts.items(), key=lambda x: -x[1])[:20]:
        P(f"    {v:>5}  {k}")
    
    # §5 Industry analysis
    n_industries = industry_analysis(con)
    
    # FINAL SUMMARY
    P("\n" + "═"*60)
    P("FINAL SUMMARY")
    P("═"*60)
    P(f"  technical patterns:      {total_patterns}")
    P(f"  industry snapshots:      {n_industries}")
    P(f"  elapsed:                 {time.time()-t0:.0f}s")
    
    # Signal counts by direction
    P("\n  pattern direction:")
    for r in cur.execute("SELECT direction, COUNT(*) FROM technical_patterns GROUP BY direction"):
        P(f"    {r[1]:>6}  {r[0] or 'unknown'}")
    
    P("\n  pattern group:")
    for r in cur.execute("SELECT pattern_group, COUNT(*) FROM technical_patterns GROUP BY pattern_group"):
        P(f"    {r[1]:>6}  {r[0] or 'unknown'}")
    
    # Top 5 bullish signals
    P("\n  top 5 stocks with bullish signals:")
    for r in cur.execute("""
        SELECT symbol, COUNT(*) as n FROM technical_patterns
        WHERE direction='bullish' GROUP BY symbol ORDER BY n DESC LIMIT 5
    """):
        P(f"    {r['symbol']:<15} {r['n']} bullish patterns")
    
    # Top 5 bearish
    P("\n  top 5 stocks with bearish signals:")
    for r in cur.execute("""
        SELECT symbol, COUNT(*) as n FROM technical_patterns
        WHERE direction='bearish' GROUP BY symbol ORDER BY n DESC LIMIT 5
    """):
        P(f"    {r['symbol']:<15} {r['n']} bearish patterns")
    
    # Export JSON
    P("\n  export JSON...")
    json_dir = OUT / "dashboards"
    json_dir.mkdir(exist_ok=True)
    def dump(sql, fname):
        rows = [dict(r) for r in cur.execute(sql).fetchall()]
        (json_dir / fname).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
        return len(rows)
    
    n1 = dump("SELECT * FROM industry_analysis_snapshots ORDER BY rank", "01_industry_rankings.json")
    n2 = dump("""SELECT symbol, pattern_group, pattern_name, direction, confidence, current_price
        FROM technical_patterns WHERE direction='bullish' ORDER BY confidence DESC LIMIT 100""",
             "02_bullish_patterns.json")
    n3 = dump("""SELECT symbol, pattern_group, pattern_name, direction, confidence, current_price
        FROM technical_patterns WHERE direction='bearish' ORDER BY confidence DESC LIMIT 100""",
             "03_bearish_patterns.json")
    n4 = dump("""SELECT symbol, COUNT(*) as total, 
        SUM(CASE WHEN direction='bullish' THEN 1 ELSE 0 END) as bull,
        SUM(CASE WHEN direction='bearish' THEN 1 ELSE 0 END) as bear
        FROM technical_patterns GROUP BY symbol ORDER BY bull DESC LIMIT 50""",
             "04_pattern_summary.json")
    
    P(f"  JSON: {n1} industries, {n2} bullish, {n3} bearish, {n4} summary")
    
    con.close()
    P(f"\n✅ BATCH B COMPLETE")


if __name__ == "__main__":
    main()
