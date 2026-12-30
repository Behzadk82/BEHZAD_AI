#!/usr/bin/env python3
"""STAGE 12 (Event-Driven) + CONSOLIDATION"""
import sqlite3, json, sys, re
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
ROOT = Path("/storage/emulated/0/Download/BEHZAD_AI")
SCHEMA_DIR = ROOT / "database" / "schema"
OUT = ROOT / "reports" / "stage12"
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)

GROUPS = [
    ("D01","مشخصات پایه نماد","TSETMC","INTEGRATED","instruments=4655"),
    ("D02","قیمت بازار","TSETMC","VALIDATED","market_data_records + intraday"),
    ("D03","تاریخچه قیمت","TSETMC","INTEGRATED","market_history=4512043"),
    ("D04","معاملات","TSETMC","PARSED","trade_count only"),
    ("D05","دفتر سفارش","TSETMC","BLOCKED","no public L2"),
    ("D06","حقیقی/حقوقی","TSETMC","VALIDATED","shareholder=2585"),
    ("D07","سهامداران","TSETMC","BLOCKED","1-day only"),
    ("D08","شاخص‌ها","TSETMC","AWAITING_SOURCE","not discovered"),
    ("D09","نسبت بنیادی","calc","FAILED","needs D10"),
    ("D10","صورت مالی","کدال","BLOCKED","PDF needs JS"),
    ("D11","تولید/فروش","کدال","AWAITING_SOURCE","in codal not extracted"),
    ("D12","رویداد شرکتی","کدال","VALIDATED","codal=1360"),
    ("D13","اخبار","رسانه","VALIDATED","news=120"),
    ("D14","احساسات","سهام‌یاب","VALIDATED","sentiment=120"),
    ("D15","صندوق‌ها","FIPIRAN","BLOCKED","FIPIRAN not discovered"),
    ("D16","مشتقات","TSETMC","INTEGRATED","contracts=2052"),
    ("D17","کالا","IME","AWAITING_SOURCE","not discovered"),
    ("D18","انرژی","IRENEX","AWAITING_SOURCE","not discovered"),
    ("D19","اقتصاد کلان","CBI","VALIDATED","macro=2 (USD/EUR)"),
    ("D20","صنعت","کدال","INTEGRATED","54 ind, 930 peer"),
    ("D21","نظارت","TSETMC","VALIDATED","status fields"),
    ("D22","ریزساختار","نیازمند","BLOCKED","no DOM"),
    ("D23","تاریخچه مالکیت","TSETMC","AWAITING_SOURCE","snapshot only"),
    ("D24","اطلاعات شرکتی","کدال","VALIDATED","codal metadata"),
]

EVENT_KEYWORDS = {
    "agm": ["مجمع"],
    "capital_increase": ["افزایش سرمایه"],
    "dividend": ["سود نقدی", "DPS"],
    "monthly_report": ["گزارش ماهانه", "عملکرد ماهانه"],
    "quarterly_report": ["سه ماهه", "۳ ماهه", "3 ماهه"],
    "annual_report": ["سالانه", "سال مالی"],
    "board_change": ["هیئت مدیره", "مدیرعامل"],
    "halt": ["توقف", "تعلیق"],
    "resume": ["بازگشایی"],
    "general_announcement": ["افشای", "اطلاعیه"],
}

def main():
    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    ts_now = datetime.now().isoformat()

    # ════ PART 1: data_group_status ════
    P("=== [1] data_group_status (24 groups) ===")
    cur.execute("""CREATE TABLE IF NOT EXISTS data_group_status (
        group_id TEXT PRIMARY KEY, group_name TEXT, primary_source TEXT,
        status TEXT, record_count INTEGER, coverage_pct REAL,
        last_checked TEXT, evidence TEXT, awaiting_reason TEXT)""")

    for gid, gname, src, status, ev in GROUPS:
        ar = "needs source" if status in ("BLOCKED","AWAITING_SOURCE") else None
        cur.execute("""INSERT INTO data_group_status
            (group_id, group_name, primary_source, status, last_checked, evidence, awaiting_reason)
            VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(group_id) DO UPDATE SET
                status=excluded.status, evidence=excluded.evidence,
                awaiting_reason=excluded.awaiting_reason, last_checked=excluded.last_checked""",
            (gid, gname, src, status, ts_now, ev, ar))
    con.commit()
    P("  done: " + str(len(GROUPS)) + " groups")

    # ════ PART 2: Migration 0035 ════
    P("\n=== [2] Migration 0035 ===")
    SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
    mig = SCHEMA_DIR / "0035_stages_08_12_consolidation.sql"
    mig.write_text("""-- 0035: Consolidation Stages 08-12
-- All tables below were created outside formal migrations during development.
-- Documented here for audit and future reference.

-- Stage 08: ML predictions (schema fixed in Stage 10)
-- Stage 09: Sentiment
--   market_sentiment_items, market_sentiment_observations
-- Stage 10: Microstructure
--   microstructure_calculation_runs
-- Stage 11: Industry
--   industry_peer_comparison, industry_concentration,
--   industry_rotation_history, industry_correlation_matrix,
--   company_industry_rankings
-- Stage 12: Event-Driven
--   event_calendar, event_impacts, macro_event_impacts
-- Data quality
--   data_group_status
""", encoding="utf-8")
    P("  wrote: " + mig.name)

    # ════ PART 3: Stage 12 tables ════
    P("\n=== [3] Stage 12 tables ===")
    cur.execute("""CREATE TABLE IF NOT EXISTS event_calendar (
        event_id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_date TEXT, symbol TEXT, instrument_id TEXT,
        event_type TEXT, title TEXT, source TEXT,
        doc_id TEXT, importance TEXT, confirmed INTEGER,
        details_json TEXT, created_at TEXT)""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ev_date ON event_calendar(event_date)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ev_sym ON event_calendar(symbol, event_date)")
    cur.execute("DELETE FROM event_calendar")

    cur.execute("""CREATE TABLE IF NOT EXISTS event_impacts (
        impact_id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT, event_date TEXT, event_type TEXT,
        event_id INTEGER, price_before REAL, price_after_1d REAL,
        price_after_5d REAL, ret_1d REAL, ret_5d REAL,
        volume_before REAL, volume_after REAL, vol_ratio REAL,
        calculated_at TEXT)""")
    cur.execute("DELETE FROM event_impacts")

    cur.execute("""CREATE TABLE IF NOT EXISTS macro_event_impacts (
        impact_id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_date TEXT, series_code TEXT, old_value REAL,
        new_value REAL, change_pct REAL,
        market_ret_after_1d REAL, affected_sectors_json TEXT,
        calculated_at TEXT)""")
    cur.execute("DELETE FROM macro_event_impacts")
    con.commit()
    P("  3 tables ready (cleared)")

    # ════ PART 4: Extract events from codal ════
    P("\n=== [4] Events from codal documents ===")
    docs = cur.execute("""
        SELECT document_id, symbol, title, published_at, company_id
        FROM company_documents WHERE title IS NOT NULL AND title != ''
    """).fetchall()
    P("  docs to classify: " + str(len(docs)))

    events_out = []
    for d in docs:
        title = d["title"] or ""
        pub = d["published_at"] or ""
        ev_date = None
        m = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", pub)
        if m:
            ev_date = m.group(1) + "-" + m.group(2).zfill(2) + "-" + m.group(3).zfill(2)
        ev_type = "other"
        for t, kws in EVENT_KEYWORDS.items():
            for kw in kws:
                if kw in title:
                    ev_type = t
                    break
            if ev_type != "other":
                break
        imp = "high" if ev_type in ("agm","capital_increase","dividend") else \
              "medium" if ev_type in ("monthly_report","quarterly_report","annual_report","halt","resume") else "low"
        events_out.append((ev_date, d["symbol"], None, ev_type, title[:200],
                          "codal", d["document_id"], imp, 1,
                          json.dumps({"company_id": d["company_id"]}), ts_now))

    cur.executemany("""INSERT INTO event_calendar
        (event_date, symbol, instrument_id, event_type, title, source,
         doc_id, importance, confirmed, details_json, created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)""", events_out)
    con.commit()
    P("  events: " + str(len(events_out)))

    # ════ PART 5: Event impacts ════
    P("\n=== [5] Calculate event impacts ===")
    events_dated = cur.execute("""
        SELECT event_id, symbol, event_date, event_type
        FROM event_calendar
        WHERE event_date IS NOT NULL AND symbol IS NOT NULL
    """).fetchall()
    P("  events with date: " + str(len(events_dated)))

    impacts = []
    skipped = 0
    for ev in events_dated:
        sym = ev["symbol"]; ev_date = ev["event_date"]
        try:
            y, m, d = ev_date.split("-")
            d_int = y + m.zfill(2) + d.zfill(2)
        except:
            skipped += 1; continue

        before = cur.execute("""
            SELECT source_date_raw, close_price, volume
            FROM market_history_records
            WHERE symbol = ? AND volume > 0 AND source_date_raw < ?
            ORDER BY source_date_raw DESC LIMIT 1
        """, (sym, d_int)).fetchone()
        if not before:
            skipped += 1; continue

        after = cur.execute("""
            SELECT source_date_raw, close_price, volume
            FROM market_history_records
            WHERE symbol = ? AND volume > 0 AND source_date_raw >= ?
            ORDER BY source_date_raw ASC LIMIT 5
        """, (sym, d_int)).fetchall()
        if not after:
            skipped += 1; continue

        bc = float(before["close_price"] or 0)
        bv = float(before["volume"] or 0)
        a1 = float(after[0]["close_price"] or 0)
        av1 = float(after[0]["volume"] or 0)
        a5 = float(after[-1]["close_price"] or 0)
        if bc <= 0:
            skipped += 1; continue

        impacts.append((
            sym, ev_date, ev["event_type"], ev["event_id"],
            bc, a1, a5,
            round((a1 - bc)/bc*100, 3), round((a5 - bc)/bc*100, 3),
            bv, av1, round(av1/bv, 3) if bv > 0 else None, ts_now
        ))
    P("  impacts computed: " + str(len(impacts)) + " (skipped: " + str(skipped) + ")")

    if impacts:
        cur.executemany("""INSERT INTO event_impacts
            (symbol, event_date, event_type, event_id, price_before,
             price_after_1d, price_after_5d, ret_1d, ret_5d,
             volume_before, volume_after, vol_ratio, calculated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", impacts)
    con.commit()

    # ════ PART 6: Macro events ════
    P("\n=== [6] Macro event impacts ===")
    macro = cur.execute("SELECT series_id, period_start, value FROM macro_observations ORDER BY series_id, period_start").fetchall()
    by_series = defaultdict(list)
    for m in macro:
        by_series[m["series_id"]].append((m["period_start"], m["value"]))
    macro_out = []
    for sid, vals in by_series.items():
        if len(vals) < 2: continue
        vals.sort()
        for i in range(1, len(vals)):
            o = vals[i-1][1]; n = vals[i][1]
            if o and o > 0:
                macro_out.append((vals[i][0], sid, o, n,
                                  round((n-o)/o*100, 4), None, None, ts_now))
    if macro_out:
        cur.executemany("""INSERT INTO macro_event_impacts
            (event_date, series_code, old_value, new_value, change_pct,
             market_ret_after_1d, affected_sectors_json, calculated_at)
            VALUES (?,?,?,?,?,?,?,?)""", macro_out)
    con.commit()
    P("  macro events: " + str(len(macro_out)) + " (note: only 2 macro observations in DB)")

    # ════ PART 7: Summary ════
    P("\n" + "="*60)
    P("STAGE 12 + CONSOLIDATION — FINAL")
    P("="*60)

    n_dgs = cur.execute("SELECT COUNT(*) FROM data_group_status").fetchone()[0]
    n_ev = cur.execute("SELECT COUNT(*) FROM event_calendar").fetchone()[0]
    n_imp = cur.execute("SELECT COUNT(*) FROM event_impacts").fetchone()[0]
    n_macro = cur.execute("SELECT COUNT(*) FROM macro_event_impacts").fetchone()[0]

    P("  data_group_status:      " + str(n_dgs))
    P("  event_calendar:         " + str(n_ev))
    P("  event_impacts:          " + str(n_imp))
    P("  macro_event_impacts:    " + str(n_macro))

    P("\n  D01-D24 status:")
    for r in cur.execute("SELECT status, COUNT(*) FROM data_group_status GROUP BY status ORDER BY 2 DESC"):
        P("    " + str(r[1]).rjust(3) + "  " + str(r[0]))

    P("\n  event types:")
    for r in cur.execute("SELECT event_type, COUNT(*) FROM event_calendar GROUP BY event_type ORDER BY 2 DESC"):
        P("    " + str(r[1]).rjust(5) + "  " + str(r[0]))

    if n_imp > 0:
        P("\n  impact stats by event type:")
        for r in cur.execute("""
            SELECT event_type, COUNT(*) as n,
                   ROUND(AVG(ret_1d), 2) as a1,
                   ROUND(AVG(ret_5d), 2) as a5
            FROM event_impacts GROUP BY event_type ORDER BY COUNT(*) DESC
        """):
            P("    " + str(r["event_type"]).ljust(22) + " n=" + str(r["n"]).rjust(4) +
              "  avg_1d=" + format(r["a1"], "+.2f") + "%  avg_5d=" + format(r["a5"], "+.02f") + "%")

    # JSON
    jdir = OUT / "dashboards"
    jdir.mkdir(exist_ok=True)
    for sql, fn in [
        ("SELECT * FROM data_group_status ORDER BY group_id", "01_data_groups.json"),
        ("SELECT * FROM event_calendar WHERE importance='high' ORDER BY event_date DESC LIMIT 200", "02_high_events.json"),
        ("SELECT * FROM event_impacts ORDER BY ABS(ret_1d) DESC LIMIT 100", "03_top_impacts.json"),
        ("SELECT * FROM macro_event_impacts", "04_macro.json"),
    ]:
        rows = [dict(r) for r in cur.execute(sql).fetchall()]
        (jdir / fn).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
    P("\n  JSON: " + str(jdir))

    con.close()
    P("\n✅ STAGE 12 + CONSOLIDATION COMPLETE")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
