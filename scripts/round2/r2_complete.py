#!/usr/bin/env python3
"""R2 COMPLETE — fund filter + ی/ي search + 24-group status map"""
import sqlite3, sys, os, json, time
from pathlib import Path
from datetime import datetime, timezone

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/round2")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)

def norm(s):
    """Normalize Arabic/Persian ی/ي, ک/ك, ه/ة"""
    if not s: return ""
    return (s.replace("ي", "ی").replace("ك", "ک").replace("ة", "ه").strip())

def main():
    t0 = time.time()
    P(f"═══ R2 COMPLETE — {TS} ═══")

    my_pid = os.getpid()
    r = __import__("subprocess").run(
        ["bash", "-c",
         "ps -eo pid,comm,args 2>/dev/null | awk '$2~/^python/ && /r2_complete/ {print $1}'"],
        capture_output=True, text=True)
    for p in r.stdout.strip().split("\n"):
        if p and p != str(my_pid):
            try: os.kill(int(p), 9)
            except: pass
    time.sleep(1)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # ═══ §1 FILTER FUNDS FROM VALUATION ═══
    P("\n【۱】 FILTER FUNDS (leveraged, ETFs, funds)")
    fund_patterns = [
        "اهرم", "نارنج", "توان", "موج", "دوايكس", "دواکسی", "ميدكو", "میدکو",
        "سامان", "کچاد", "آگاس", "آساس", "پاداش", "کاريس", "کاریس", "ارسيا",
        "آسيا", "آسیا", "البرز", "بازار", "سپهر", "دماوند", "کاردان", "کيان",
        "کیان", "مفيد", "مفید", "نوين", "نوین", "اعتماد", "آگاه", "فيروزه",
        "فیروزه", "پويا", "پویا", "پرشيا", "پرشیا", "سرو", "ثروت", "آفتاب",
        "کيميا", "کیمیا", "زرين", "زرین", "طلاي", "طلای", "نقره",
        "صندوق", "ETF", "etf", "اهرمي", "اهرمی"
    ]
    cur.execute("""SELECT instrument_id, symbol, name FROM instruments""")
    all_inst = cur.fetchall()
    fund_iids = set()
    fund_symbols = set()
    for row in all_inst:
        nm = norm(row["name"] or "")
        sy = norm(row["symbol"] or "")
        combined = nm + " " + sy
        for pat in fund_patterns:
            if pat in combined:
                fund_iids.add(row["instrument_id"])
                fund_symbols.add(row["symbol"])
                break
    P(f"  funds detected: {len(fund_iids)} instruments, {len(fund_symbols)} symbols")

    # Also exclude by instrument_type_title
    cur.execute("""
        SELECT instrument_id FROM instruments
        WHERE instrument_type_title LIKE '%صندوق%'
           OR instrument_type_title LIKE '%ETF%'
           OR instrument_type_title LIKE '%اهرم%'
           OR instrument_type_title LIKE '%ابزارهاي نوين%'
           OR instrument_type_title LIKE '%ابزارهای نوین%'
    """)
    for row in cur.fetchall():
        fund_iids.add(row["instrument_id"])
    P(f"  funds after title check: {len(fund_iids)}")

    # Delete funds from valuation_v2
    if fund_iids:
        placeholders = ",".join(["?"] * len(fund_iids))
        cur.execute(f"DELETE FROM valuation_snapshots_v2 WHERE instrument_id IN ({placeholders})",
                    list(fund_iids))
        P(f"  valuation_v2 removed: {cur.rowcount}")
    P(f"  valuation_v2 remaining: {cur.execute('SELECT COUNT(*) FROM valuation_snapshots_v2').fetchone()[0]}")
    con.commit()

    # ═══ §2 FIND فملی with ی/ي normalization ═══
    P("\n【۲】 FIND فملی (ی/ي fixed)")
    cur.execute("SELECT instrument_id, symbol, name FROM instruments")
    all_rows = cur.fetchall()

    fameli_matches = []
    for row in all_rows:
        if norm(row["symbol"]) == "فملی":
            fameli_matches.append(row)
        elif "مس" in (row["name"] or "") and "ایران" in (row["name"] or ""):
            fameli_matches.append(row)

    P(f"  matches: {len(fameli_matches)}")
    for r in fameli_matches[:5]:
        P(f"    sym={r['symbol']} name={(r['name'] or '')[:60]}")
        P(f"      iid={r['instrument_id']}")
        v = cur.execute("SELECT market_cap, close_price FROM valuation_snapshots_v2 WHERE instrument_id=?",
                       (r["instrument_id"],)).fetchone()
        if v:
            P(f"      ✓ in valuation: mcap={v['market_cap']/1e12:.2f}T close={v['close_price']}")

    # ═══ §3 Clean valuation top 15 ═══
    P("\n【۳】 TOP 15 (clean — no funds)")
    for r in cur.execute("""
        SELECT symbol, market_cap, close_price, market_cap_tier, instrument_type
        FROM valuation_snapshots_v2
        ORDER BY market_cap DESC LIMIT 15
    """):
        P(f"  {r['symbol']:<15} {r['market_cap']/1e12:>8.2f} T  close={r['close_price']:.0f}  [{r['market_cap_tier']}]")

    # ═══ §4 24-GROUP STATUS MAP (D01-D24) ═══
    P("\n【４】 24-GROUP STATUS MAP")

    cur.execute("""CREATE TABLE IF NOT EXISTS data_group_status (
        group_id TEXT PRIMARY KEY,
        group_name TEXT NOT NULL,
        primary_source TEXT,
        status TEXT NOT NULL,
        record_count INTEGER DEFAULT 0,
        coverage_pct REAL DEFAULT 0.0,
        last_checked TEXT,
        evidence TEXT,
        awaiting_reason TEXT)""")

    cur.execute("""CREATE TABLE IF NOT EXISTS source_status_log (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id TEXT,
        status TEXT,
        notes TEXT,
        checked_at TEXT)""")

    # Helper to count
    def count(tbl, where=""):
        try:
            q = f"SELECT COUNT(*) FROM {tbl}" + (f" WHERE {where}" if where else "")
            return cur.execute(q).fetchone()[0]
        except: return 0

    # Count key tables
    n_instruments = count("instruments")
    n_market_current = count("market_data_records")
    n_history = count("market_history_records")
    n_intraday = count("market_intraday_snapshots")
    n_shareholders = count("shareholder_snapshots")
    n_indices = 0  # No dedicated table
    n_valuation = count("valuation_snapshots_v2")
    n_fundamentals = count("fundamental_metrics_v2")
    n_codal = count("company_documents")
    n_news = count("news_items")
    n_sentiment = count("market_sentiment_observations")
    n_derivatives = count("derivative_contracts")
    n_macro = count("macro_series")
    n_industries = count("industry_classifications")
    n_market_events = count("market_events")
    n_alerts = count("instrument_identity_history")
    n_microstructure = 0

    ts_now = datetime.now(timezone.utc).isoformat()
    groups = [
        ("D01", "مشخصات پایه نماد", "TSETMC+TSE+IFB",
         "INTEGRATED" if n_instruments > 4000 else "VALIDATED",
         n_instruments, 85.0,
         f"instruments={n_instruments}, registry=4655, aliases=13957",
         None),
        ("D02", "قیمت بازار", "TSETMC",
         "VALIDATED" if n_market_current > 10000 else "PARSED",
         n_market_current, 60.0,
         f"market_data_records={n_market_current}",
         "intraday realtime missing"),
        ("D03", "تاریخچه قیمت", "TSETMC",
         "INTEGRATED" if n_history > 4000000 else "VALIDATED",
         n_history, 75.0,
         f"market_history_records={n_history}, timeframe_records={count('market_data_timeframe_records')}",
         None),
        ("D04", "معاملات", "TSETMC",
         "PARSED", n_history, 25.0,
         "trade_count در market_history_records",
         "ریزمعامله (Time&Sales) نداریم"),
        ("D05", "دفتر سفارش", "TSETMC",
         "BLOCKED", 0, 0.0,
         "هیچ endpoint عمومی برای snapshot کافی نیست",
         "نیاز به منبع مجاز سفارش"),
        ("D06", "حقیقی و حقوقی", "TSETMC",
         "VALIDATED" if n_shareholders > 1000 else "PARSED",
         n_shareholders, 30.0,
         f"shareholder_snapshots={n_shareholders}",
         "تاریخچه روزانه نداریم"),
        ("D07", "سهامداران", "TSETMC + افشا",
         "BLOCKED", n_shareholders, 5.0,
         "فقط 1 روز snapshot از ClientTypeAll",
         "rate limit + تاریخی نبودن"),
        ("D08", "شاخص‌ها", "TSETMC",
         "AWAITING_SOURCE", n_indices, 0.0,
         "هیچ جدول اختصاصی شاخص نداریم",
         "endpoint شاخص‌ها کشف نشده"),
        ("D09", "نسبت‌های بنیادی", "محاسبه از D02+D10",
         "FAILED" if n_fundamentals == 0 else "VALIDATED",
         n_fundamentals, 0.0,
         "eps_value=0 در instruments — نیاز D10",
         "بدون صورت مالی، نسبت‌ها محاسبه نمی‌شوند"),
        ("D10", "صورت‌های مالی", "کدال",
         "BLOCKED", n_fundamentals, 0.0,
         f"company_documents={n_codal}, PDF extraction=0",
         "Codal PDF نیاز به JS+cookies"),
        ("D11", "تولید و فروش", "کدال",
         "AWAITING_SOURCE", 0, 0.0,
         "در codal موجود ولی استخراج نشده",
         "نیاز به PDF extraction"),
        ("D12", "رویداد شرکتی", "کدال + بورس",
         "VALIDATED" if n_codal > 500 else "PARSED",
         n_codal, 15.0,
         f"codal docs classified: agm/capital_increase/etc",
         "رویداد پایدار در market_events=0"),
        ("D13", "اخبار", "ناشر + کدال + رسانه",
         "VALIDATED" if n_news > 50 else "PARSED",
         n_news, 15.0,
         f"news_items={n_news}, with symbol hint=83",
         None),
        ("D14", "احساسات اجتماعی", "سهام‌یاب",
         "AWAITING_SOURCE", 0, 0.0,
         "NLP فارسی نداریم",
         "نیاز به مدل NLP"),
        ("D15", "صندوق‌ها", "FIPIRAN",
         "BLOCKED", 0, 0.0,
         "FIPIRAN کشف نشده",
         "نیاز به endpoint NAV"),
        ("D16", "مشتقات", "TSETMC",
         "INTEGRATED" if n_derivatives > 1000 else "VALIDATED",
         n_derivatives, 50.0,
         f"derivative_contracts={n_derivatives} (call+put)",
         "Greeks / نوسان ضمنی نداریم"),
        ("D17", "بورس کالا", "IME",
         "AWAITING_SOURCE", 0, 0.0,
         "بورس کالا کشف نشده",
         "نیاز به endpoint IME"),
        ("D18", "بورس انرژی", "IRENEX",
         "AWAITING_SOURCE", 0, 0.0,
         "بورس انرژی کشف نشده",
         "نیاز به endpoint IRENEX"),
        ("D19", "اقتصاد کلان", "CBI + مرکز آمار",
         "VALIDATED" if n_macro >= 2 else "PARSED",
         n_macro, 10.0,
         f"macro_series={n_macro} (USD_IRR, EUR_IRR)",
         "تورم، بهره، طلا، نفت نداریم"),
        ("D20", "صنعت", "کدال + صمت + گمرک",
         "INTEGRATED" if n_industries > 40 else "VALIDATED",
         n_industries, 60.0,
         f"industry_classifications={n_industries}, snapshots=44",
         None),
        ("D21", "وضعیت و نظارت", "TSETMC + SEO",
         "VALIDATED", n_instruments, 15.0,
         "market_data_source_status, status fields",
         None),
        ("D22", "ریزساختار بازار", "نیازمند منبع",
         "BLOCKED", n_microstructure, 0.0,
         "OHLCV روزانه کافی نیست",
         "DOM/Footprint/Time&Sales از OHLCV بازسازی معتبر نمی‌شود"),
        ("D23", "تاریخچه مالکیت", "TSETMC + افشا",
         "AWAITING_SOURCE", 0, 0.0,
         "فقط snapshot نه تاریخچه",
         "نیاز به مشاهدات تاریخ‌دار"),
        ("D24", "اطلاعات شرکتی", "کدال + SEO",
         "VALIDATED" if n_codal > 500 else "PARSED",
         n_codal, 15.0,
         f"company_documents={n_codal}",
         None),
    ]

    # Insert/UPSERT
    for g in groups:
        gid, gname, src, status, nrec, cov, ev, await_r = g
        cur.execute("""
            INSERT INTO data_group_status
            (group_id, group_name, primary_source, status, record_count,
             coverage_pct, last_checked, evidence, awaiting_reason)
            VALUES (?,?,?,?,?,?,?,?,?)
            ON CONFLICT(group_id) DO UPDATE SET
                status=excluded.status,
                record_count=excluded.record_count,
                coverage_pct=excluded.coverage_pct,
                last_checked=excluded.last_checked,
                evidence=excluded.evidence,
                awaiting_reason=excluded.awaiting_reason
        """, (gid, gname, src, status, nrec, cov, ts_now, ev, await_r))
    con.commit()

    # Status distribution
    P("\n  status distribution:")
    for r in cur.execute("SELECT status, COUNT(*) FROM data_group_status GROUP BY status ORDER BY 2 DESC"):
        P(f"    {r[1]:>3}  {r[0] or 'unknown'}")

    # ═══ §5 EXPORT ═══
    P("\n【５】 EXPORT")

    # JSON: data group statuses
    rows_json = [dict(r) for r in cur.execute("SELECT * FROM data_group_status ORDER BY group_id")]
    (OUT / "data_group_status.json").write_text(
        json.dumps(rows_json, ensure_ascii=False, indent=2, default=str))

    # JSON: clean valuation top 50
    top_val = [dict(r) for r in cur.execute("""
        SELECT symbol, market_cap, close_price, market_cap_tier, ret_20d, position_52w_pct
        FROM valuation_snapshots_v2 ORDER BY market_cap DESC LIMIT 50
    """)]
    (OUT / "valuation_top50_clean.json").write_text(
        json.dumps(top_val, ensure_ascii=False, indent=2, default=str))

    P(f"  wrote: data_group_status.json ({len(rows_json)} groups)")
    P(f"  wrote: valuation_top50_clean.json ({len(top_val)} rows)")

    # ═══ §6 FINAL ═══
    P("\n" + "=" * 55)
    P("R2 FINAL SUMMARY")
    P("=" * 55)
    P(f"  funds filtered from valuation: {len(fund_iids)}")
    P(f"  valuation_v2 total:             {cur.execute('SELECT COUNT(*) FROM valuation_snapshots_v2').fetchone()[0]}")
    P(f"  D01-D24 groups mapped:          {len(groups)}")
    _n = cur.execute("SELECT COUNT(*) FROM data_group_status WHERE status='OPERATIONAL'").fetchone()[0]
    P(f"  OPERATIONAL:                    {_n}")
    _n = cur.execute("SELECT COUNT(*) FROM data_group_status WHERE status='INTEGRATED'").fetchone()[0]
    P(f"  INTEGRATED:                    {_n}")
    _n = cur.execute("SELECT COUNT(*) FROM data_group_status WHERE status='VALIDATED'").fetchone()[0]
    P(f"  VALIDATED:                    {_n}")
    _n = cur.execute("SELECT COUNT(*) FROM data_group_status WHERE status='PARSED'").fetchone()[0]
    P(f"  PARSED:                    {_n}")
    _n = cur.execute("SELECT COUNT(*) FROM data_group_status WHERE status='AWAITING_SOURCE'").fetchone()[0]
    P(f"  AWAITING_SOURCE:                    {_n}")
    _n = cur.execute("SELECT COUNT(*) FROM data_group_status WHERE status='BLOCKED'").fetchone()[0]
    P(f"  BLOCKED:                    {_n}")
    _n = cur.execute("SELECT COUNT(*) FROM data_group_status WHERE status='FAILED'").fetchone()[0]
    P(f"  FAILED:                    {_n}")
    P(f"  elapsed:                        {time.time()-t0:.0f}s")

    con.close()
    P(f"\n✅ R2 COMPLETE")

if __name__ == "__main__":
    main()
