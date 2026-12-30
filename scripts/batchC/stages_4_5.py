#!/usr/bin/env python3
"""BATCH C — Stages 4+5 (Valuation from data + Codal PDF fundamentals)"""
import sqlite3, sys, os, subprocess, json, time, re, gzip, io
import urllib.request
import numpy as np
from pathlib import Path
from datetime import datetime, timezone

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batchC")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0"
PERSIAN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

def P(s=""): print(s, flush=True)
def to_num(s):
    if not s: return None
    try:
        return float(s.translate(PERSIAN).replace(",","").replace("،","").replace(" ",""))
    except: return None


def main():
    t0 = time.time()
    P(f"═══ BATCH C — STAGES 4+5 — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["bash","-c","ps -eo pid,comm,args 2>/dev/null | awk '$2~/^python/ && /stages_4_5/ {print $1}'"], capture_output=True, text=True)
    for p in r.stdout.strip().split("\n"):
        if p and p != str(my_pid):
            try: os.kill(int(p), 9)
            except: pass
    time.sleep(2)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # ─── §1 TSETMC endpoints for fundamentals
    P("\n【۱】 TSETMC endpoints test")
    sample = cur.execute("SELECT instrument_id, symbol FROM instruments WHERE symbol='خودرو'").fetchone()
    iid = sample["instrument_id"] if sample else "46348559193224090"
    P(f"  sample: {sample['symbol'] if sample else '?'}")
    for name, url in [
        ("instinfofast", f"http://old.tsetmc.com/tsev2/data/instinfofast.aspx?i={iid}&c=57+"),
        ("InstInfo",     f"http://old.tsetmc.com/tsev2/data/InstInfo.aspx?i={iid}"),
    ]:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=10) as rr:
                d = rr.read()
                if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
                t = d.decode("utf-8", errors="replace")
                P(f"  {name:<15} {'✓' if len(t) > 30 else '✗'} {len(t)}c :: {t[:100]}")
        except Exception as e:
            P(f"  {name:<15} ✗ {str(e)[:60]}")

    # ─── §2 Valuation
    P("\n【۲】 Valuation (from shares × price)")
    cur.execute("""CREATE TABLE IF NOT EXISTS valuation_snapshots (
        snap_id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_date TEXT NOT NULL, symbol TEXT, instrument_id TEXT,
        close_price REAL, shares_outstanding REAL, market_cap REAL, tier TEXT,
        ret_1d REAL, ret_5d REAL, ret_20d REAL, ret_60d REAL,
        high_52w REAL, low_52w REAL, position_52w_pct REAL,
        volume_avg_20 REAL, turnover_avg_20 REAL,
        eps REAL, pe REAL, calculated_at TEXT NOT NULL)""")
    cur.execute("CREATE INDEX idx_vs_sym ON valuation_snapshots(symbol)")
    cur.execute("CREATE INDEX idx_vs_tier ON valuation_snapshots(tier)")
    cur.execute("DELETE FROM valuation_snapshots")
    con.commit()

    stocks = cur.execute("""
        SELECT h.instrument_id, MAX(i.symbol) as symbol,
               MAX(i.shares_outstanding) as shares,
               MAX(i.eps_value) as eps, MAX(i.sector_pe) as pe
        FROM market_history_records h
        INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
        LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
        WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
          AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
          AND h.volume > 0
        GROUP BY h.instrument_id
    """).fetchall()
    P(f"  stocks: {len(stocks)}")

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ts_now = datetime.now(timezone.utc).isoformat()
    rows = []
    for s in stocks:
        iid = s["instrument_id"]
        sym = s["symbol"] or ""
        shares = s["shares"] or 0
        hist = cur.execute("""
            SELECT close_price, high_price, low_price, volume
            FROM market_history_records WHERE instrument_id=? AND volume>0
            ORDER BY source_date_raw DESC LIMIT 260
        """, (iid,)).fetchall()
        if len(hist) < 20: continue
        closes = [h[0] for h in hist]; highs = [h[1] for h in hist]
        lows = [h[2] for h in hist]; vols = [h[3] for h in hist]
        c = closes[0]
        if c <= 10: continue
        mcap = shares * c
        r1 = (c - closes[1]) / closes[1] * 100 if closes[1] else 0
        r5 = (c - closes[min(5,len(closes)-1)]) / closes[min(5,len(closes)-1)] * 100 if len(closes)>5 else 0
        r20 = (c - closes[min(20,len(closes)-1)]) / closes[min(20,len(closes)-1)] * 100 if len(closes)>20 else 0
        r60 = (c - closes[min(60,len(closes)-1)]) / closes[min(60,len(closes)-1)] * 100 if len(closes)>60 else 0
        w = min(252, len(closes))
        h52 = max(highs[:w]); l52 = min(lows[:w])
        pos = (c - l52) / (h52 - l52) * 100 if (h52 - l52) > 0 else 50
        v20 = float(np.mean(vols[:20]))
        t20 = float(np.mean([v*p for v,p in zip(vols[:20], closes[:20])]))
        tier = "large" if mcap >= 500e9 else "mid" if mcap >= 100e9 else "small" if mcap >= 10e9 else "micro"
        rows.append((today, sym, iid, c, shares, mcap, tier,
                     round(r1,3), round(r5,3), round(r20,3), round(r60,3),
                     round(h52,2), round(l52,2), round(pos,2),
                     round(v20,0), round(t20,0),
                     s["eps"], s["pe"], ts_now))

    cur.executemany("""INSERT INTO valuation_snapshots
        (snapshot_date, symbol, instrument_id, close_price, shares_outstanding, market_cap, tier,
         ret_1d, ret_5d, ret_20d, ret_60d, high_52w, low_52w, position_52w_pct,
         volume_avg_20, turnover_avg_20, eps, pe, calculated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", rows)
    con.commit()
    P(f"  valuation: {len(rows)}")
    for r in cur.execute("SELECT tier, COUNT(*) FROM valuation_snapshots GROUP BY tier"):
        P(f"    {r[0]:<8} {r[1]:>5}")
    P("\n  top 5 mcap:")
    for r in cur.execute("SELECT symbol, market_cap, close_price, tier FROM valuation_snapshots ORDER BY market_cap DESC LIMIT 5"):
        P(f"    {r[0]:<15} {r[1]/1e9:>10.1f}B  close={r[2]:.0f}  [{r[3]}]")

    # ─── §3 Codal PDF download (test 30)
    P("\n【۳】 Codal PDFs (30 test)")
    docs = cur.execute("""
        SELECT document_id, symbol, title, url
        FROM company_documents
        WHERE (title LIKE '%صورت%' OR title LIKE '%ترازنامه%' OR title LIKE '%سود و زیان%')
          AND url IS NOT NULL AND url != ''
        ORDER BY published_at DESC LIMIT 30
    """).fetchall()
    P(f"  financial docs: {len(docs)}")
    for d in docs[:3]: P(f"    {d['symbol']}: {d['url'][:90]}")

    cur.execute("""CREATE TABLE IF NOT EXISTS financial_documents_text (
        text_id INTEGER PRIMARY KEY AUTOINCREMENT,
        document_id TEXT UNIQUE, symbol TEXT, title TEXT, url TEXT,
        content_text TEXT, content_length INTEGER,
        extraction_status TEXT, downloaded_at TEXT)""")
    con.commit()

    try:
        from pypdf import PdfReader
    except ImportError:
        P("  ✗ pypdf not installed"); PdfReader = None

    downloaded = extracted = 0
    for i, d in enumerate(docs):
        url = d["url"]
        if not url.startswith(("http://","https://")):
            url = "https://codal.ir" + (url if url.startswith("/") else "/" + url)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://codal.ir/"})
            with urllib.request.urlopen(req, timeout=20) as rr:
                pdf = rr.read()
            if len(pdf) < 1000: continue
            downloaded += 1
            txt = ""; err = None
            if PdfReader:
                try:
                    reader = PdfReader(io.BytesIO(pdf))
                    parts = []
                    for page in reader.pages[:15]:
                        try: parts.append(page.extract_text() or "")
                        except: pass
                    txt = "\n".join(parts)
                    if len(txt) > 100: extracted += 1
                except Exception as e: err = str(e)[:50]
            try:
                cur.execute("""INSERT OR IGNORE INTO financial_documents_text
                    (document_id, symbol, title, url, content_text, content_length, extraction_status, downloaded_at)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (d["document_id"], d["symbol"], d["title"][:200], url,
                     txt[:50000], len(txt),
                     "extracted" if len(txt)>100 else f"empty:{err}" if err else "empty",
                     datetime.now(timezone.utc).isoformat()))
                con.commit()
            except: pass
            if (i+1) % 5 == 0: P(f"    [{i+1}/30] pdf={len(pdf)}c txt={len(txt)}c")
        except Exception as e:
            if i < 3: P(f"    [{i+1}] FAIL {str(e)[:50]}")
        time.sleep(0.3)
    P(f"  downloaded={downloaded} extracted={extracted}")

    # ─── §4 Ratio extraction
    P("\n【۴】 Fundamental ratio extraction")
    cur.execute("""CREATE TABLE IF NOT EXISTS fundamental_metrics (
        metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT, instrument_id TEXT, extracted_at TEXT,
        revenue REAL, net_income REAL, total_assets REAL, total_equity REAL,
        eps REAL, book_value_per_share REAL,
        pe REAL, pb REAL, roe REAL, roa REAL,
        extraction_confidence TEXT, source_document_id TEXT)""")
    cur.execute("DELETE FROM fundamental_metrics")
    con.commit()

    pats = {
        "revenue":       [r"درآمد\s*(?:عملیاتی|فروش|کل)[^\d]{0,40}([\d۰-۹,]+)"],
        "net_income":    [r"سود\s*\(?\s*زیان\s*\)?\s*خالص[^\d]{0,40}([\d۰-۹,]+)"],
        "total_assets":  [r"جمع\s*دارایی[^\d]{0,40}([\d۰-۹,]+)"],
        "total_equity":  [r"جمع\s*حقوق\s*صاحبان\s*سهام[^\d]{0,40}([\d۰-۹,]+)"],
    }
    text_docs = cur.execute("SELECT document_id, symbol, content_text FROM financial_documents_text WHERE content_length>500").fetchall()
    P(f"  docs with text: {len(text_docs)}")
    extracted_ratios = 0
    for doc in text_docs:
        txt = doc["content_text"]; sym = doc["symbol"]
        metrics = {}
        for k, ps in pats.items():
            for p in ps:
                m = re.search(p, txt)
                if m:
                    v = to_num(m.group(1))
                    if v and v > 0: metrics[k] = v; break
        if not metrics: continue
        iid_row = cur.execute("SELECT instrument_id, shares_outstanding FROM instruments WHERE symbol=? LIMIT 1", (sym,)).fetchone()
        iid = iid_row[0] if iid_row else None
        shares = iid_row[1] if iid_row and iid_row[1] else 0
        pe = pb = roe = roa = eps = bvps = None
        if metrics.get("net_income") and metrics.get("total_equity") and metrics["total_equity"]>0:
            roe = metrics["net_income"] / metrics["total_equity"] * 100
        if metrics.get("net_income") and metrics.get("total_assets") and metrics["total_assets"]>0:
            roa = metrics["net_income"] / metrics["total_assets"] * 100
        if shares>0 and metrics.get("net_income"): eps = metrics["net_income"]/shares
        if shares>0 and metrics.get("total_equity"): bvps = metrics["total_equity"]/shares
        price_row = cur.execute("SELECT close_price FROM valuation_snapshots WHERE symbol=? LIMIT 1", (sym,)).fetchone()
        if price_row and eps and eps>0: pe = price_row[0]/eps
        if price_row and bvps and bvps>0: pb = price_row[0]/bvps
        conf = "high" if len(metrics)>=3 else "medium" if len(metrics)>=2 else "low"
        try:
            cur.execute("""INSERT INTO fundamental_metrics
                (symbol, instrument_id, extracted_at, revenue, net_income, total_assets, total_equity,
                 eps, book_value_per_share, pe, pb, roe, roa, extraction_confidence, source_document_id)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (sym, iid, datetime.now(timezone.utc).isoformat(),
                 metrics.get("revenue"), metrics.get("net_income"),
                 metrics.get("total_assets"), metrics.get("total_equity"),
                 eps, bvps, pe, pb, roe, roa, conf, doc["document_id"]))
            extracted_ratios += 1
        except: pass
    con.commit()
    P(f"  fundamentals: {extracted_ratios}")

    # ─── FINAL
    P("\n" + "="*60)
    P("FINAL SUMMARY")
    P("="*60)
    P(f"  valuation:   {cur.execute('SELECT COUNT(*) FROM valuation_snapshots').fetchone()[0]}")
    P(f"  pdf text:    {cur.execute('SELECT COUNT(*) FROM financial_documents_text').fetchone()[0]}")
    P(f"  fundamentals:{cur.execute('SELECT COUNT(*) FROM fundamental_metrics').fetchone()[0]}")
    P(f"  elapsed:     {time.time()-t0:.0f}s")

    json_dir = OUT / "dashboards"; json_dir.mkdir(exist_ok=True)
    for sql, fn in [
        ("SELECT * FROM valuation_snapshots ORDER BY market_cap DESC LIMIT 200", "01_top_valued.json"),
        ("SELECT symbol, revenue, net_income, total_equity, roe, pe, pb FROM fundamental_metrics WHERE extraction_confidence != 'low'", "02_fundamentals.json"),
    ]:
        rs = [dict(x) for x in cur.execute(sql).fetchall()]
        (json_dir/fn).write_text(json.dumps(rs, ensure_ascii=False, indent=2, default=str))

    con.close()
    P("\n✅ BATCH C COMPLETE")


if __name__ == "__main__":
    main()
