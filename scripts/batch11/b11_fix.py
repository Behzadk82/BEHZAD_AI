#!/usr/bin/env python3
"""B11-FIX: diagnose + fix 01_overview.json (regime column issue)"""
import sqlite3, json, sys, subprocess, os
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch11/dashboards")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)

def main():
    P(f"═══ B11-FIX — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b11_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b11_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(DB, timeout=60)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # 1. Check columns
    P("\n【۱】 Diagnose market_overview_snapshots")
    cols = [c[1] for c in cur.execute("PRAGMA table_info(market_overview_snapshots)").fetchall()]
    P(f"  columns: {cols}")
    has_regime = "regime" in cols
    P(f"  regime exists: {'YES' if has_regime else 'NO — adding'}")
    
    if not has_regime:
        cur.execute("ALTER TABLE market_overview_snapshots ADD COLUMN regime TEXT")
        con.commit()
        P("  regime column added ✓")

    # 2. Check snapshot data
    P("\n【۲】 Check snapshot row")
    snap = cur.execute("SELECT * FROM market_overview_snapshots ORDER BY snapshot_id DESC LIMIT 1").fetchone()
    if snap:
        P(f"  snapshot_id: {snap['snapshot_id']}")
        P(f"  total_stocks: {snap['total_stocks']}")
        P(f"  advancers: {snap['advancers']} decliners: {snap['decliners']}")
        P(f"  avg_change_pct: {snap['avg_change_pct']}")
        try:
            regime_val = snap["regime"]
            P(f"  regime: {regime_val if regime_val else 'NULL'}")
        except (IndexError, KeyError):
            P("  regime: column not accessible via Row")
            regime_val = None
        
        # Compute and update regime
        total = snap["total_stocks"] or 1
        adv = snap["advancers"] or 0
        dec = snap["decliners"] or 0
        ob = snap["overbought_count"] or 0
        os_ = snap["oversold_count"] or 0
        avg = snap["avg_change_pct"] or 0
        if ob > total * 0.3 and os_ > total * 0.3: regime = "volatile"
        elif adv > total * 0.55 and avg > 0: regime = "bull"
        elif dec > total * 0.55 and avg < 0: regime = "bear"
        else: regime = "sideways"
        
        cur.execute("UPDATE market_overview_snapshots SET regime=? WHERE snapshot_id=?", (regime, snap["snapshot_id"]))
        con.commit()
        P(f"  regime updated: {regime}")
    else:
        P("  ⚠ no snapshot row")
        sys.exit("STOP: no snapshot data")

    # 3. Test view
    P("\n【۳】 Test v_dashboard_overview")
    try:
        cur.execute("DROP VIEW IF EXISTS v_dashboard_overview")
        cur.execute("""
            CREATE VIEW v_dashboard_overview AS
            SELECT snapshot_id, snapshot_date, total_stocks, advancers, decliners, unchanged,
                   avg_change_pct, market_breadth_pct, overbought_count, oversold_count,
                   macd_bullish_count, macd_bearish_count, uptrend_count, downtrend_count,
                   regime, calculated_at
            FROM market_overview_snapshots
            ORDER BY snapshot_id DESC LIMIT 1
        """)
        con.commit()
        P("  view recreated ✓")
    except Exception as e:
        P(f"  CREATE VIEW ERR: {e}")
        sys.exit("STOP")

    P("\n【۴】 SELECT from view")
    try:
        rows = cur.execute("SELECT * FROM v_dashboard_overview").fetchall()
        P(f"  rows: {len(rows)}")
        if rows:
            d = dict(rows[0])
            P(f"  keys: {list(d.keys())}")
            for k in ["snapshot_date","total_stocks","advancers","decliners","avg_change_pct","regime"]:
                P(f"    {k}: {d.get(k)}")
    except Exception as e:
        P(f"  SELECT ERR: {e}")
        sys.exit("STOP")

    # 5. Regenerate 01_overview.json
    P("\n【۵】 Regenerate 01_overview.json")
    try:
        rows = cur.execute("SELECT * FROM v_dashboard_overview").fetchall()
        data = [dict(r) for r in rows]
        (OUT / "01_overview.json").write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str))
        P(f"  ✓ wrote {len(data)} rows")
    except Exception as e:
        P(f"  WRITE ERR: {e}")

    # 6. Verify all 5 files
    P("\n【۶】 Verify all JSON files")
    expected = ["01_overview.json","02_top_gainers.json","03_top_losers.json","04_top_volume.json","05_screeners.json"]
    for f in expected:
        p = OUT / f
        if p.exists():
            sz = p.stat().st_size
            try:
                d = json.loads(p.read_text())
                P(f"  ✓ {f:<22} {len(d):>4} rows  {sz:>7}b")
            except Exception as e:
                P(f"  ⚠ {f:<22} {sz}b invalid: {e}")
        else:
            P(f"  ✗ {f:<22} MISSING")

    # 7. Print 01_overview content
    P("\n【۷】 01_overview.json content")
    try:
        p = OUT / "01_overview.json"
        if p.exists():
            P(p.read_text()[:1000])
    except Exception as e:
        P(f"  err: {e}")

    con.close()
    P(f"\n✅ B11-FIX complete")

if __name__ == "__main__":
    main()
