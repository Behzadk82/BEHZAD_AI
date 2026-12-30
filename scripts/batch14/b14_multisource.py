#!/usr/bin/env python3
"""B14: Multi-source — shareholders + news + macro + codal retry"""
import sqlite3, json, sys, os, subprocess, urllib.request, gzip, time, re
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch14")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0"

def P(s=""): print(s, flush=True)

def get(url, headers=None, timeout=15):
    try:
        h = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate",
             "Accept": "text/html,application/json,*/*"}
        if headers: h.update(headers)
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except Exception:
        return None


def main():
    t0 = time.time()
    P(f"═══ B14 MULTI-SOURCE — {TS} ═══")

    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b14_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b14_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # 1. Tables
    P("\n【۱】 Create tables")
    cur.execute("""CREATE TABLE IF NOT EXISTS shareholder_snapshots (
        snap_id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT, instrument_id TEXT, snapshot_date TEXT,
        source_id TEXT, real_shareholders INTEGER, legal_shareholders INTEGER,
        real_volume REAL, legal_volume REAL, real_pct REAL, legal_pct REAL,
        raw_json TEXT, fetched_at TEXT)""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_sh_sym ON shareholder_snapshots(symbol, snapshot_date)")

    cur.execute("""CREATE TABLE IF NOT EXISTS macro_series (
        series_id INTEGER PRIMARY KEY AUTOINCREMENT,
        series_code TEXT NOT NULL, series_name TEXT,
        date TEXT NOT NULL, value REAL, unit TEXT,
        source_id TEXT, fetched_at TEXT,
        UNIQUE(series_code, date))""")

    cur.execute("""CREATE TABLE IF NOT EXISTS news_items (
        news_id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT, link TEXT UNIQUE, source TEXT,
        published_at TEXT, fetched_at TEXT,
        symbol_hint TEXT, category TEXT)""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ni_src ON news_items(source, published_at)")

    cur.execute("""CREATE TABLE IF NOT EXISTS source_probe_log (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_name TEXT, category TEXT, url TEXT,
        success INTEGER, response_len INTEGER, sample TEXT,
        probed_at TEXT)""")

    con.commit()
    P("  ✓")

    probe_log = []
    def log_probe(name, cat, url, resp):
        ok = 1 if resp and len(resp) > 30 else 0
        sample = resp[:200] if resp else ""
        probe_log.append((name, cat, url[:150], ok, len(resp) if resp else 0, sample, datetime.now().isoformat()))

    # 2. TSETMC shareholder endpoints
    P("\n【۲】 Shareholder endpoints (TSETMC)")
    sample = cur.execute("SELECT instrument_id FROM instruments WHERE symbol='خودرو'").fetchone()
    iid = sample[0] if sample else "46348559193224090"

    sh_endpoints = [
        ("Shareholder", "http://old.tsetmc.com/tsev2/data/Shareholder.aspx?i={id}"),
        ("ClientType", "http://old.tsetmc.com/tsev2/data/ClientType.aspx?i={id}"),
        ("ClientTypeAll", "http://old.tsetmc.com/tsev2/data/ClientTypeAll.aspx"),
    ]
    working_sh = []
    for name, tmpl in sh_endpoints:
        url = tmpl.replace("{id}", iid) if "{id}" in tmpl else tmpl
        resp = get(url, timeout=12)
        log_probe(name, "shareholder", url, resp)
        if resp and len(resp) > 20:
            P(f"  {name:<15} ✓ {len(resp):>6}c :: {resp[:120]}")
            working_sh.append((name, tmpl))
        else:
            P(f"  {name:<15} ✗")

    # 3. News RSS
    P("\n【۳】 News RSS endpoints")
    rss_sources = [
        ("donya", "https://donya-e-eqtesad.com/rss"),
        ("fars", "https://www.farsnews.ir/rss"),
        ("isna", "https://isna.ir/rss"),
        ("tasnim", "https://www.tasnimnews.com/fa/rss/feed"),
        ("mehr", "https://www.mehrnews.com/rss"),
        ("irna", "https://www.irna.ir/rss"),
        ("eghtesadnews", "https://www.eghtesadnews.com/rss"),
        ("shabestan", "https://shabestan.ir/rss"),
    ]
    working_rss = []
    for name, url in rss_sources:
        resp = get(url, timeout=12)
        log_probe(name, "news", url, resp)
        ok = resp and len(resp) > 200 and ("<rss" in resp.lower() or "<feed" in resp.lower() or "<rdf" in resp.lower())
        if ok:
            P(f"  {name:<15} ✓ {len(resp):>7}c")
            working_rss.append((name, url, resp))
        else:
            P(f"  {name:<15} ✗ ({len(resp) if resp else 0}c)")

    # 4. Macro
    P("\n【۴】 Macro sources")
    macro_endpoints = [
        ("bonbast", "https://www.bonbast.com/"),
        ("cbi", "https://www.cbi.ir/"),
        ("amar", "https://www.amar.org.ir/"),
    ]
    working_macro = []
    for name, url in macro_endpoints:
        resp = get(url, timeout=12)
        log_probe(name, "macro", url, resp)
        ok = resp and len(resp) > 500
        P(f"  {name:<15} {'✓' if ok else '✗'} ({len(resp) if resp else 0}c)")
        if ok: working_macro.append((name, url, resp))

    # 5. Codal retry
    P("\n【۵】 Codal retry")
    codal_methods = [
        ("codal_search_UA", "https://search.codal.ir/api/search/v2/q?PageNumber=1&PageSize=10&Category=-1",
         {"Referer": "https://search.codal.ir/", "Origin": "https://search.codal.ir"}),
        ("codal_search_alt", "https://search.codal.ir/api/search/v2/q?PageNumber=1&PageSize=10",
         {"Referer": "https://www.codal.ir/"}),
        ("codal360", "https://codal360.ir/", {}),
        ("tahlilha", "https://tahlilha.com/", {}),
    ]
    working_codal = []
    for name, url, hdrs in codal_methods:
        resp = get(url, headers=hdrs, timeout=12)
        log_probe(name, "codal", url, resp)
        if resp and len(resp) > 100:
            P(f"  {name:<20} ✓ {len(resp):>7}c :: {resp[:100]}")
            working_codal.append((name, url, hdrs))
        else:
            P(f"  {name:<20} ✗ ({len(resp) if resp else 0}c)")

    # 6. Collect shareholders
    if working_sh:
        P(f"\n【۶】 Collect shareholders (top 100)")
        top = cur.execute("""
            SELECT h.instrument_id, MAX(i.symbol) as symbol
            FROM market_history_records h
            LEFT JOIN instruments i ON h.instrument_id=i.instrument_id
            WHERE h.source_date_raw >= '20261201' AND h.volume > 0
            GROUP BY h.instrument_id
            ORDER BY SUM(h.volume * h.close_price) DESC LIMIT 100
        """).fetchall()
        P(f"  stocks: {len(top)}")
        sh_name, sh_tmpl = working_sh[0]
        ts_now = datetime.now().isoformat()
        n_sh = 0
        for i, s in enumerate(top):
            sid = s["instrument_id"]; sym = s["symbol"]
            url = sh_tmpl.replace("{id}", sid) if "{id}" in sh_tmpl else sh_tmpl
            resp = get(url, timeout=10)
            if not resp: continue
            try:
                cur.execute("""INSERT INTO shareholder_snapshots
                    (symbol, instrument_id, snapshot_date, source_id, raw_json, fetched_at)
                    VALUES (?,?,?,?,?,?)""",
                    (sym, sid, TS[:8], sh_name, resp[:5000], ts_now))
                if cur.rowcount > 0: n_sh += 1
            except: pass
            if (i+1) % 20 == 0:
                con.commit()
                P(f"    {i+1}/{len(top)} ({time.time()-t0:.0f}s)")
        con.commit()
        P(f"  collected: {n_sh}")

    # 7. Collect news
    if working_rss:
        P(f"\n【۷】 Collect news ({len(working_rss)} sources × 50)")
        ts_now = datetime.now().isoformat()
        n_news = 0
        for name, url, raw in working_rss:
            try:
                root = ET.fromstring(raw)
                items = root.findall(".//item")
                if not items:
                    items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
                cnt = 0
                for item in items[:50]:
                    try:
                        t_el = item.find("title") if item.find("title") is not None else item.find("{http://www.w3.org/2005/Atom}title")
                        l_el = item.find("link") if item.find("link") is not None else item.find("{http://www.w3.org/2005/Atom}link")
                        p_el = item.find("pubDate") if item.find("pubDate") is not None else item.find("{http://www.w3.org/2005/Atom}published")
                        title = (t_el.text or "").strip() if t_el is not None else ""
                        link = ""
                        if l_el is not None:
                            link = (l_el.text or l_el.get("href") or "").strip()
                        pub = (p_el.text or "").strip() if p_el is not None else ""
                        if not title or not link: continue
                        cur.execute("""INSERT OR IGNORE INTO news_items
                            (title, link, source, published_at, fetched_at)
                            VALUES (?,?,?,?,?)""",
                            (title[:500], link[:500], name, pub, ts_now))
                        if cur.rowcount > 0:
                            n_news += 1; cnt += 1
                    except: continue
                P(f"    {name:<15} +{cnt}")
            except Exception as e:
                P(f"    {name} parse err: {e}")
        con.commit()
        P(f"  news added: {n_news}")

    # 8. Save probe log
    P("\n【۸】 Save probe log")
    cur.executemany("""INSERT INTO source_probe_log
        (source_name, category, url, success, response_len, sample, probed_at)
        VALUES (?,?,?,?,?,?,?)""", probe_log)
    con.commit()
    P(f"  probes: {len(probe_log)}")

    # 9. Summary
    P("\n【۹】 Summary")
    P(f"  shareholder_snapshots: {cur.execute('SELECT COUNT(*) FROM shareholder_snapshots').fetchone()[0]}")
    P(f"  news_items:            {cur.execute('SELECT COUNT(*) FROM news_items').fetchone()[0]}")
    P(f"  macro_series:          {cur.execute('SELECT COUNT(*) FROM macro_series').fetchone()[0]}")
    P(f"  source_probe_log:      {len(probe_log)}")

    P("\n  sources کار می‌کند:")
    for r in cur.execute("SELECT category, source_name, response_len FROM source_probe_log WHERE success=1 ORDER BY category, source_name"):
        P(f"    [{r['category']:<12}] {r['source_name']:<20} {r['response_len']:>8}c")

    P("\n  sources نمی‌کند:")
    for r in cur.execute("SELECT category, source_name FROM source_probe_log WHERE success=0 ORDER BY category, source_name"):
        P(f"    [{r['category']:<12}] {r['source_name']}")

    P(f"\n  elapsed: {time.time()-t0:.0f}s")

    # Save report
    with open(OUT / f"b14_report_{TS}.txt", "w", encoding="utf-8") as f:
        f.write(f"B14 MULTI-SOURCE REPORT — {TS}\n\n")
        f.write("=== Probes ===\n")
        for p in probe_log:
            f.write(f"  [{p[1]:<12}] {p[0]:<20} {'OK' if p[3] else 'FAIL':<4} {p[4]:>8}c\n")
        f.write(f"\nShareholders: {cur.execute('SELECT COUNT(*) FROM shareholder_snapshots').fetchone()[0]}\n")
        f.write(f"News: {cur.execute('SELECT COUNT(*) FROM news_items').fetchone()[0]}\n")
        f.write(f"Working RSS: {[r[0] for r in working_rss]}\n")
        f.write(f"Working SH: {[r[0] for r in working_sh]}\n")
        f.write(f"Working macro: {[r[0] for r in working_macro]}\n")
        f.write(f"Working codal: {[r[0] for r in working_codal]}\n")

    con.close()
    P(f"\n✅ B14 COMPLETE")


if __name__ == "__main__":
    main()
