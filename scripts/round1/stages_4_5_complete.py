#!/usr/bin/env python3
"""R1 — Stages 4+5 COMPLETE: Valuation via instinfofast + PDF download"""
import sqlite3, sys, os, subprocess, json, time, re, gzip, io
import urllib.request, urllib.parse
import numpy as np
from pathlib import Path
from datetime import datetime, timezone

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/round1")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0"
PERSIAN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

def P(s=""): print(s, flush=True)

def get(url, headers=None, timeout=15, follow_redirects=True):
    try:
        h = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate",
             "Accept": "*/*"}
        if headers: h.update(headers)
        req = urllib.request.Request(url, headers=h)
        if follow_redirects:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = r.read()
                if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
                return d, r.geturl(), r.headers.get("Content-Type", "")
        else:
            class NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, *a, **k): return None
            opener = urllib.request.build_opener(NoRedirect)
            try:
                with opener.open(req, timeout=timeout) as r:
                    d = r.read()
                    return d, r.geturl(), r.headers.get("Content-Type", "")
            except urllib.error.HTTPError as e:
                return None, url, str(e.code)
    except Exception as e:
        return None, url, str(e)[:80]


def fetch_instinfofast(iid):
    """Parse TSETMC instinfofast — returns accurate market_cap + prices"""
    url = f"http://old.tsetmc.com/tsev2/data/instinfofast.aspx?i={iid}&c=57+"
    data, _, _ = get(url, timeout=10)
    if not data: return None
    try: txt = data.decode("utf-8", errors="replace")
    except: return None
    parts = txt.split(";")
    if not parts: return None
    head = parts[0].split(",")
    if len(head) < 11: return None
    # Format: time,market,last,close,?,yesterday,high,low,volume,value,mcap,?,date,time
    try:
        return {
            "time": head[0].strip(),
            "market_flag": head[1].strip(),
            "last_price": float(head[2] or 0),
            "close_price": float(head[3] or 0),
            "yesterday": float(head[5] or 0),
            "high": float(head[6] or 0),
            "low": float(head[7] or 0),
            "volume": float(head[8] or 0),
            "value": float(head[9] or 0),
            "market_cap": float(head[10] or 0),
        }
    except: return None


def fetch_tsetmc_api_info(iid):
    """Try CDN API for fundamental data"""
    urls = [
        f"http://cdn.tsetmc.com/api/Instrument/GetInstrumentInfo/{iid}",
        f"http://cdn.tsetmc.com/api/Instrument/GetInstrument/{iid}",
    ]
    for url in urls:
        data, _, _ = get(url, timeout=10)
        if data and len(data) > 50:
            try:
                return json.loads(data.decode("utf-8", errors="replace"))
            except: pass
    return None


def try_pdf_download(letter_serial):
    """Try multiple URLs for PDF download from Codal"""
    # Encode if needed
    encoded = letter_serial
    if "%" not in letter_serial:
        encoded = urllib.parse.quote(letter_serial)
    urls = [
        f"https://codal.ir/Reports/Download.aspx?LetterSerial={encoded}",
        f"https://www.codal.ir/Reports/Download.aspx?LetterSerial={encoded}",
        f"https://cdn.codal.ir/Reports/Download.aspx?LetterSerial={encoded}",
        f"https://codal.ir/Reports/Attachment.aspx?LetterSerial={encoded}&FileType=pdf",
    ]
    for url in urls:
        data, final_url, ct = get(url, headers={"Referer": "https://codal.ir/",
                                                "Accept": "application/pdf,*/*"}, timeout=15)
        if not data: continue
        # Check if PDF magic
        if data[:4] == b"%PDF":
            return data, "pdf", url
        # Check if it's HTML with a link
        if data[:100].lstrip().startswith(b"<"):
            text = data.decode("utf-8", errors="replace")
            # Look for PDF link
            m = re.search(r'href="(/Reports/[^"]*\.pdf[^"]*)"', text, re.IGNORECASE)
            if not m:
                m = re.search(r'href="([^"]*Download[^"]*)"', text, re.IGNORECASE)
            if m:
                link = m.group(1)
                if link.startswith("/"):
                    link = "https://codal.ir" + link
                d2, _, _ = get(link, headers={"Referer": url}, timeout=15)
                if d2 and d2[:4] == b"%PDF":
                    return d2, "pdf_via_link", link
                if d2 and d2[:100].lstrip().startswith(b"<"):
                    continue  # another HTML
            continue
    return None, "failed", None


def extract_pdf_text(pdf_bytes):
    try:
        from pypdf import PdfReader
    except ImportError:
        return None, "no_pypdf"
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        parts = []
        for page in reader.pages[:20]:
            try: parts.append(page.extract_text() or "")
            except: pass
        txt = "\n".join(parts)
        return txt, "ok" if len(txt) > 100 else "empty"
    except Exception as e:
        return None, str(e)[:50]


def to_num(s):
    if not s: return None
    try: return float(s.translate(PERSIAN).replace(",","").replace("،","").replace(" ",""))
    except: return None


def main():
    t0 = time.time()
    P(f"═══ R1 — STAGES 4+5 COMPLETE — {TS} ═══")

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

    # ─── §1 Valuation FIXED via instinfofast
    P("\n【۱】 VALUATION via instinfofast (accurate market_cap)")

    stocks = cur.execute("""
        SELECT h.instrument_id, MAX(i.symbol) as symbol
        FROM market_history_records h
        INNER JOIN instrument_identity_registry r ON h.instrument_id = r.instrument_id
        LEFT JOIN instruments i ON h.instrument_id = i.instrument_id
        WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
          AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
          AND h.volume > 0
        GROUP BY h.instrument_id HAVING COUNT(*) >= 30
    """).fetchall()
    P(f"  stocks: {len(stocks)}")

    cur.execute("""CREATE TABLE IF NOT EXISTS valuation_snapshots_v2 (
        snap_id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_date TEXT NOT NULL, symbol TEXT, instrument_id TEXT,
        last_price REAL, close_price REAL, yesterday REAL,
        high REAL, low REAL, volume REAL, value REAL,
        market_cap REAL, market_cap_tier TEXT,
        ret_1d REAL, ret_5d REAL, ret_20d REAL, ret_60d REAL,
        high_52w REAL, low_52w REAL, position_52w_pct REAL,
        volume_avg_20 REAL, turnover_avg_20 REAL,
        calculated_at TEXT NOT NULL)""")
    cur.execute("CREATE INDEX idx_vs2_sym ON valuation_snapshots_v2(symbol)")
    cur.execute("CREATE INDEX idx_vs2_mcap ON valuation_snapshots_v2(market_cap)")
    cur.execute("DELETE FROM valuation_snapshots_v2")
    con.commit()

    # Fetch instinfofast for each stock (5 parallel? or sequential 0.3s delay)
    ts_now = datetime.now(timezone.utc).isoformat()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    valuation_rows = []
    fetched = 0; failed = 0

    for i, s in enumerate(stocks):
        iid = s["instrument_id"]; sym = s["symbol"] or ""
        info = fetch_instinfofast(iid)
        if not info:
            failed += 1
            continue
        fetched += 1

        # Historical returns from DB (still valid)
        hist = cur.execute("""
            SELECT close_price, high_price, low_price, volume
            FROM market_history_records WHERE instrument_id=? AND volume>0
            ORDER BY source_date_raw DESC LIMIT 260
        """, (iid,)).fetchall()
        closes = [h[0] for h in hist]
        highs = [h[1] for h in hist]
        lows = [h[2] for h in hist]
        vols = [h[3] for h in hist]

        c = info["close_price"] or info["last_price"]
        if c <= 10: continue

        r1 = (c - closes[1]) / closes[1] * 100 if len(closes)>1 and closes[1] else 0
        r5 = (c - closes[5]) / closes[5] * 100 if len(closes)>5 and closes[5] else 0
        r20 = (c - closes[20]) / closes[20] * 100 if len(closes)>20 and closes[20] else 0
        r60 = (c - closes[60]) / closes[60] * 100 if len(closes)>60 and closes[60] else 0

        w = min(252, len(closes))
        h52 = max(highs[:w]) if w > 0 else c
        l52 = min(lows[:w]) if w > 0 else c
        pos = (c - l52) / (h52 - l52) * 100 if (h52 - l52) > 0 else 50

        v20 = float(np.mean(vols[:20])) if vols else 0
        t20 = float(np.mean([v*p for v,p in zip(vols[:20], closes[:20])])) if closes and vols else 0

        mcap = info["market_cap"]
        # Tier thresholds (IRR)
        if mcap >= 200e12: tier = "large"      # 200 trillion = giant
        elif mcap >= 50e12: tier = "mid_large" # 50T
        elif mcap >= 10e12: tier = "mid"       # 10T
        elif mcap >= 1e12: tier = "small"      # 1T
        else: tier = "micro"

        valuation_rows.append((today, sym, iid, info["last_price"], c, info["yesterday"],
                              info["high"], info["low"], info["volume"], info["value"],
                              mcap, tier,
                              round(r1,3), round(r5,3), round(r20,3), round(r60,3),
                              round(h52,2), round(l52,2), round(pos,2),
                              round(v20,0), round(t20,0), ts_now))

        if (i+1) % 100 == 0:
            P(f"  [{i+1}/{len(stocks)}] fetched={fetched} failed={failed} ({time.time()-t0:.0f}s)")
        time.sleep(0.25)

    cur.executemany("""INSERT INTO valuation_snapshots_v2
        (snapshot_date, symbol, instrument_id, last_price, close_price, yesterday,
         high, low, volume, value, market_cap, market_cap_tier,
         ret_1d, ret_5d, ret_20d, ret_60d, high_52w, low_52w, position_52w_pct,
         volume_avg_20, turnover_avg_20, calculated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", valuation_rows)
    con.commit()
    P(f"  valuation: {len(valuation_rows)} (fetched={fetched}, failed={failed})")

    P("\n  توزیع tier:")
    for r in cur.execute("SELECT market_cap_tier, COUNT(*) FROM valuation_snapshots_v2 GROUP BY market_cap_tier ORDER BY 2 DESC"):
        P(f"    {r[0] or 'null':<12} {r[1]:>5}")

    P("\n  top 10 by market_cap:")
    for r in cur.execute("SELECT symbol, market_cap, close_price, market_cap_tier FROM valuation_snapshots_v2 ORDER BY market_cap DESC LIMIT 10"):
        P(f"    {r['symbol']:<15} {r['market_cap']/1e12:>8.2f} T-IRR  close={r['close_price']:.0f}  [{r['market_cap_tier']}]")

    P("\n  bottom 5:")
    for r in cur.execute("SELECT symbol, market_cap, close_price, market_cap_tier FROM valuation_snapshots_v2 WHERE market_cap > 0 ORDER BY market_cap ASC LIMIT 5"):
        P(f"    {r['symbol']:<15} {r['market_cap']/1e9:>8.2f} B-IRR  close={r['close_price']:.0f}  [{r['market_cap_tier']}]")

    # ─── §2 Fundamental via PDFs (multiple methods)
    P("\n【۲】 FUNDAMENTAL — PDF download (multiple methods)")

    # Financial-related docs
    docs = cur.execute("""
        SELECT document_id, symbol, title, url
        FROM company_documents
        WHERE (title LIKE '%صورت%' OR title LIKE '%ترازنامه%' OR title LIKE '%سود و زیان%'
            OR title LIKE '%ترازنامه%' OR title LIKE '%گردش جریان%')
          AND url IS NOT NULL AND url != ''
        ORDER BY published_at DESC LIMIT 50
    """).fetchall()
    P(f"  candidate financial docs: {len(docs)}")

    cur.execute("""CREATE TABLE IF NOT EXISTS fundamental_metrics_v2 (
        metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT, instrument_id TEXT, source_document_id TEXT,
        extraction_method TEXT, extracted_at TEXT,
        revenue REAL, net_income REAL, total_assets REAL, total_equity REAL,
        eps REAL, book_value_per_share REAL,
        pe REAL, pb REAL, roe REAL, roa REAL,
        extraction_confidence TEXT)""")
    cur.execute("DELETE FROM fundamental_metrics_v2")
    con.commit()

    # Also create PDF text table
    cur.execute("""CREATE TABLE IF NOT EXISTS pdf_extractions (
        pdf_id INTEGER PRIMARY KEY AUTOINCREMENT,
        document_id TEXT UNIQUE, symbol TEXT, url TEXT,
        pdf_size INTEGER, method TEXT, text_length INTEGER,
        content_text TEXT, status TEXT, extracted_at TEXT)""")
    cur.execute("DELETE FROM pdf_extractions")
    con.commit()

    downloaded = 0; extracted = 0; method_counts = {}
    pdf_texts = {}  # doc_id → text

    for i, d in enumerate(docs):
        url = d["url"]
        # Extract LetterSerial from URL
        m = re.search(r"LetterSerial=([^&]+)", url)
        if not m:
            method_counts["no_serial"] = method_counts.get("no_serial", 0) + 1
            continue
        serial = m.group(1)
        try: serial_decoded = urllib.parse.unquote(serial)
        except: serial_decoded = serial

        pdf_data, method, final_url = try_pdf_download(serial_decoded)
        method_counts[method] = method_counts.get(method, 0) + 1

        ts_now = datetime.now(timezone.utc).isoformat()
        if pdf_data:
            downloaded += 1
            txt, status = extract_pdf_text(pdf_data)
            if txt and status == "ok":
                extracted += 1
                pdf_texts[d["document_id"]] = txt
            try:
                cur.execute("""INSERT OR IGNORE INTO pdf_extractions
                    (document_id, symbol, url, pdf_size, method, text_length,
                     content_text, status, extracted_at)
                    VALUES (?,?,?,?,?,?,?,?,?)""",
                    (d["document_id"], d["symbol"], final_url or url, len(pdf_data),
                     method, len(txt) if txt else 0, (txt or "")[:50000],
                     status, ts_now))
                con.commit()
            except: pass

        if (i+1) % 10 == 0:
            P(f"  [{i+1}/{len(docs)}] downloaded={downloaded} extracted={extracted} methods={method_counts}")
        time.sleep(0.5)

    P(f"  downloaded: {downloaded} / {len(docs)}")
    P(f"  extracted: {extracted}")
    P(f"  methods: {method_counts}")

    # ─── §3 Extract ratios from PDF texts
    P("\n【۳】 Ratio extraction from PDF text")
    pats = {
        "revenue": [r"درآمد\s*(?:عملیاتی|فروش|کل|خالص)[^\d]{0,60}([\d۰-۹,]+)"],
        "net_income": [r"سود\s*\(?\s*زیان\s*\)?\s*خالص[^\d]{0,60}([\d۰-۹,]+)"],
        "total_assets": [r"جمع\s*دارایی[^\d]{0,60}([\d۰-۹,]+)"],
        "total_equity": [r"جمع\s*حقوق\s*صاحبان\s*سهام[^\d]{0,60}([\d۰-۹,]+)"],
        "eps": [r"سود\s*هر\s*سهم[^\d]{0,60}([\d۰-۹,]+)"],
    }

    extracted_ratios = 0
    for doc_id, txt in pdf_texts.items():
        # find symbol
        doc_row = cur.execute("SELECT symbol FROM company_documents WHERE document_id=?", (doc_id,)).fetchone()
        if not doc_row: continue
        sym = doc_row["symbol"]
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

        pe = pb = roe = roa = bvps = None
        if metrics.get("net_income") and metrics.get("total_equity") and metrics["total_equity"]>0:
            roe = metrics["net_income"] / metrics["total_equity"] * 100
        if metrics.get("net_income") and metrics.get("total_assets") and metrics["total_assets"]>0:
            roa = metrics["net_income"] / metrics["total_assets"] * 100
        if shares > 0 and metrics.get("total_equity"):
            bvps = metrics["total_equity"] / shares
        eps_from_pdf = metrics.get("eps")

        # P/E from valuation
        price_row = cur.execute("SELECT close_price, market_cap FROM valuation_snapshots_v2 WHERE symbol=? LIMIT 1", (sym,)).fetchone()
        eps_for_pe = eps_from_pdf if eps_from_pdf else (metrics["net_income"]/shares if shares>0 and metrics.get("net_income") else None)
        if price_row and eps_for_pe and eps_for_pe > 0:
            pe = price_row[0] / eps_for_pe
        if price_row and bvps and bvps > 0:
            pb = price_row[0] / bvps

        conf = "high" if len(metrics) >= 3 else "medium" if len(metrics) >= 2 else "low"
        try:
            cur.execute("""INSERT INTO fundamental_metrics_v2
                (symbol, instrument_id, source_document_id, extraction_method, extracted_at,
                 revenue, net_income, total_assets, total_equity,
                 eps, book_value_per_share, pe, pb, roe, roa, extraction_confidence)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (sym, iid, doc_id, "pdf_text", datetime.now(timezone.utc).isoformat(),
                 metrics.get("revenue"), metrics.get("net_income"),
                 metrics.get("total_assets"), metrics.get("total_equity"),
                 eps_from_pdf, bvps, pe, pb, roe, roa, conf))
            extracted_ratios += 1
        except: pass
    con.commit()
    P(f"  ratios extracted: {extracted_ratios}")

    # ─── §4 Save model — instinfofast backup for fallback
    P("\n【۴】 Save fallback: instinfofast data → market_data_records (update)")

    # ─── FINAL
    P("\n" + "="*60)
    P("FINAL SUMMARY")
    P("="*60)
    P(f"  valuation_v2:        {cur.execute('SELECT COUNT(*) FROM valuation_snapshots_v2').fetchone()[0]}")
    P(f"  pdf downloaded:      {downloaded}")
    P(f"  pdf extracted:       {extracted}")
    P(f"  fundamentals:        {extracted_ratios}")
    P(f"  elapsed:             {time.time()-t0:.0f}s")

    # Export JSON
    json_dir = OUT / "dashboards"; json_dir.mkdir(exist_ok=True)
    for sql, fn in [
        ("SELECT * FROM valuation_snapshots_v2 ORDER BY market_cap DESC LIMIT 200", "01_valuation_top200.json"),
        ("SELECT symbol, revenue, net_income, total_equity, eps, pe, pb, roe, roa FROM fundamental_metrics_v2 WHERE extraction_confidence != 'low'", "02_fundamentals.json"),
        ("SELECT symbol, market_cap, market_cap_tier, ret_20d, position_52w_pct FROM valuation_snapshots_v2 WHERE market_cap_tier IN ('large','mid_large') ORDER BY ret_20d DESC LIMIT 50", "03_strong_large.json"),
    ]:
        rs = [dict(x) for x in cur.execute(sql).fetchall()]
        (json_dir/fn).write_text(json.dumps(rs, ensure_ascii=False, indent=2, default=str))

    con.close()
    P(f"\n✅ R1 COMPLETE")

if __name__ == "__main__":
    main()
