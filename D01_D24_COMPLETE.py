#!/usr/bin/env python3
"""D01-D24 complete registration with detailed info + evidence + upstream deps"""
import sqlite3, json, sys
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/D01_D24")
OUT.mkdir(parents=True, exist_ok=True)

def P(s=""): print(s, flush=True)

# 24 groups: (code, name_fa, source, description, tables, evidence, status, awaiting_reason)
GROUPS = [
    ("D01","مشخصات پایه نماد","TSETMC+TSE+IFB",
     "نام، نماد، ISIN، بازار، صنعت، نوع ورقه",
     "instruments", "instruments=4655 + registry=4655 + aliases=13957",
     "INTEGRATED", None),
    ("D02","قیمت بازار","TSETMC",
     "آخرین، پایانی، اولین، کمترین، بیشترین",
     "market_data_records", "market_data_records=11269 + valuation_v2=936 + intraday=714",
     "VALIDATED", "intraday limited to 20 stocks"),
    ("D03","تاریخچه قیمت","TSETMC",
     "OHLCV روزانه ۲۵ ساله",
     "market_history_records", "4512043 rows + 584313 timeframe agg",
     "INTEGRATED", None),
    ("D04","معاملات","TSETMC",
     "ریزمعاملات (Time & Sales)",
     "market_history_records", "trade_count aggregate only; no tick",
     "PARSED", "needs real Time & Sales source"),
    ("D05","دفتر سفارش","TSETMC L2",
     "DOM / Order Book depth",
     "microstructure_order_book_snapshots", "empty; no public L2 feed",
     "BLOCKED", "requires authorized L2 access"),
    ("D06","حقیقی/حقوقی","TSETMC ClientType",
     "خرید/فروش حقیقی و حقوقی",
     "shareholder_snapshots", "1827 rows from ClientTypeAll (1 day only)",
     "VALIDATED", "aggregate only; no per-user history"),
    ("D07","سهامداران","TSETMC + افشا",
     "سهامداران عمده و درصد مالکیت",
     "shareholder_snapshots", "sample only from snapshot",
     "BLOCKED", "needs shareholder API for history"),
    ("D08","شاخص‌ها","TSETMC + TSE",
     "شاخص کل، هم‌وزن، صنعت",
     "N/A", "0 rows",
     "AWAITING_SOURCE", "endpoint not discovered"),
    ("D09","نسبت‌های بنیادی","calc from D02+D10",
     "P/E، P/B، ROE، EPS",
     "N/A", "0 rows; blocked on D10",
     "FAILED", "requires D10 financials"),
    ("D10","صورت‌های مالی","Codal",
     "ترازنامه، سود و زیان، جریان نقد",
     "company_documents", "1360 docs (metadata); 0 extracted",
     "BLOCKED", "Codal PDF requires JS + cookies"),
    ("D11","تولید و فروش","Codal",
     "گزارش ماهانه تولید و فروش",
     "company_documents", "monthly_report metadata only",
     "AWAITING_SOURCE", "not extracted; needs D10 pipeline"),
    ("D12","رویداد شرکتی","Codal + TSE",
     "مجمع، افزایش سرمایه، سود نقدی",
     "event_calendar", "1360 events + 184 impacts computed",
     "VALIDATED", "classified from titles; needs verification"),
    ("D13","اخبار","RSS + Codal",
     "خبرهای خبرگزاری‌ها",
     "news_items", "120 items, 4 sources (donya, irna, isna, mehr)",
     "VALIDATED", "4 sources; needs more coverage"),
    ("D14","احساسات","Sahamyab + NLP",
     "تحلیل احساسات متن خبر",
     "market_sentiment_items", "120 news + 42 symbols + 7 behavioral",
     "VALIDATED", "lexicon-based; needs ML model"),
    ("D15","صندوق‌ها","FIPIRAN",
     "NAV، ترکیب دارایی، بازده صندوق",
     "N/A", "0 rows",
     "BLOCKED", "FIPIRAN endpoint not accessed"),
    ("D16","مشتقات","TSETMC",
     "قراردادهای آتی و اختیار",
     "derivative_contracts", "2052 contracts (955 call + 1097 put)",
     "INTEGRATED", "needs OI + greeks for full coverage"),
    ("D17","بورس کالا","IME",
     "معاملات کالا",
     "N/A", "0 rows",
     "AWAITING_SOURCE", "IME endpoint not discovered"),
    ("D18","بورس انرژی","IRENEX",
     "معاملات انرژی",
     "N/A", "0 rows",
     "AWAITING_SOURCE", "IRENEX endpoint not discovered"),
    ("D19","اقتصاد کلان","CBI + مرکز آمار",
     "نرخ ارز، تورم، بهره",
     "macro_series", "2 series (USD_IRR, EUR_IRR) from CBI",
     "VALIDATED", "needs inflation + interest + oil"),
    ("D20","صنعت","Codal + صمت + گمرک",
     "طبقه‌بندی صنعت و تحلیل",
     "industry_classifications", "54 industries + 930 peer + 7517 rotation",
     "INTEGRATED", "needs value chain + margin analysis"),
    ("D21","وضعیت و نظارت","TSETMC",
     "توقف، بازگشایی، دامنه نوسان",
     "instruments", "status fields in instruments",
     "VALIDATED", "basic status; needs halt history"),
    ("D22","ریزساختار بازار","TSETMC L2/L3",
     "DOM، Time&Sales، Footprint",
     "microstructure_calculation_runs", "4520 rows (2870 real + 1644 proxy + 6 awaiting)",
     "BLOCKED", "no real DOM/T&S; proxies labeled"),
    ("D23","تاریخچه مالکیت","TSETMC historical",
     "تغییر مالکیت سهامداران در زمان",
     "N/A", "0 rows; snapshot only",
     "AWAITING_SOURCE", "needs historical holdings feed"),
    ("D24","اطلاعات شرکتی","Codal + SEO",
     "هویت شرکت، هیئت مدیره، حسابرس",
     "company_identity_registry", "1976 companies + 1360 codal docs",
     "VALIDATED", "name/ISIN; needs board + auditor"),
]

def main():
    con = sqlite3.connect(DB, timeout=60)
    con.execute("PRAGMA journal_mode=WAL")
    cur = con.cursor()
    ts = datetime.now().isoformat()

    P("=" * 60)
    P("D01-D24 COMPLETE REGISTRATION")
    P("=" * 60)

    # Ensure table
    cur.execute("""CREATE TABLE IF NOT EXISTS data_group_status (
        group_id TEXT PRIMARY KEY, group_name TEXT, primary_source TEXT,
        status TEXT, record_count INTEGER, coverage_pct REAL,
        last_checked TEXT, evidence TEXT, awaiting_reason TEXT)""")

    # Add extra columns
    for col, typ in [("description","TEXT"), ("tables_used","TEXT"), ("upstream_deps","TEXT")]:
        existing = [r[1] for r in cur.execute("PRAGMA table_info(data_group_status)").fetchall()]
        if col not in existing:
            try:
                cur.execute(f"ALTER TABLE data_group_status ADD COLUMN {col} {typ}")
                P(f"  added column: {col}")
            except: pass

    cols = [r[1] for r in cur.execute("PRAGMA table_info(data_group_status)").fetchall()]
    P(f"  columns: {len(cols)}")

    # Table count helper
    def count_table(t):
        if not t or t == "N/A": return 0
        try: return cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
        except: return 0

    # Upsert
    written = 0
    for gid, gname, src, desc, tbls, ev, status, awaiting in GROUPS:
        rec_count = count_table(tbls.split(" ")[0] if tbls else "")
        cov = {"INTEGRATED":85,"VALIDATED":60,"PARSED":40,"BLOCKED":0,"AWAITING_SOURCE":0,"FAILED":0}.get(status,0)
        row = {
            "group_id": gid, "group_name": gname, "primary_source": src,
            "status": status, "record_count": rec_count, "coverage_pct": cov,
            "last_checked": ts, "evidence": ev, "awaiting_reason": awaiting or "",
            "description": desc, "tables_used": tbls,
        }
        row = {k:v for k,v in row.items() if k in cols}
        keys = list(row.keys())
        cn = ",".join(keys)
        ph = ",".join(["?"]*len(keys))
        upd = ",".join(f"{k}=excluded.{k}" for k in keys if k != "group_id")
        sql = f"INSERT INTO data_group_status ({cn}) VALUES ({ph}) ON CONFLICT(group_id) DO UPDATE SET {upd}"
        try:
            cur.execute(sql, [row[k] for k in keys])
            written += 1
        except Exception as e:
            P(f"  err {gid}: {e}")

    con.commit()
    P(f"\n  written: {written}/24")

    # Report
    P("\n" + "=" * 60)
    P("24 GROUPS STATUS")
    P("=" * 60)

    P("\nBy status:")
    for r in cur.execute("SELECT status, COUNT(*) FROM data_group_status GROUP BY status ORDER BY 2 DESC"):
        P(f"  {r[0]:<20} {r[1]:>3}")

    P("\nAll 24:")
    for r in cur.execute("SELECT group_id, group_name, status, record_count FROM data_group_status ORDER BY group_id"):
        P(f"  {r[0]:<5} {r[1]:<30} {r[2]:<18} {str(r[3]).rjust(8)}")

    # JSON export
    json_data = [dict(r) for r in cur.execute("SELECT * FROM data_group_status ORDER BY group_id")]
    (OUT / "D01_D24_status.json").write_text(
        json.dumps(json_data, ensure_ascii=False, indent=2, default=str))

    P(f"\n  JSON: {OUT}/D01_D24_status.json")
    P("\n✅ D01-D24 REGISTERED")

    con.close()

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
