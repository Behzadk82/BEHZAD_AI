#!/usr/bin/env python3
"""B15: Codal massive + ClientTypeAll + News NLP — one pass"""
import sqlite3, sys, os, subprocess, urllib.request, gzip, time, json
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch15")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"

def P(s=""): print(s, flush=True)

def get(url, headers=None, timeout=15):
    try:
        h = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate", "Accept": "*/*"}
        if headers: h.update(headers)
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except: return None


def main():
    t0 = time.time()
    P(f"═══ B15 COMPLETE — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b15_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b15_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # ─── ۱. Codal massive ───
    P("\n【۱】 Codal massive scrape")
    hdrs = {"Referer": "https://search.codal.ir/", "Origin": "https://search.codal.ir"}
    doc_cols = [c[1] for c in cur.execute("PRAGMA table_info(company_documents)").fetchall()]
    P(f"  columns: {len(doc_cols)} — {doc_cols}")

    # probe page 1
    url1 = "https://search.codal.ir/api/search/v2/q?PageNumber=1&PageSize=100&Category=-1"
    resp = get(url1, headers=hdrs)
    if not resp: sys.exit("  ✗ codal unreachable")
    try:
        data = json.loads(resp)
        letters = data.get("Letters", [])
        P(f"  Total={data.get('Total')}  Page={data.get('Page')}  letters_in_page={len(letters)}")
        if letters:
            dates = [(l.get("PublishDateTime","") or "")[:10] for l in letters[:3]]
            P(f"  dates: {dates}")
    except Exception as e:
        sys.exit(f"  ✗ parse err: {e}")

    seen = set()
    codal_added = 0
    pages_ok = 0

    for page in range(1, 31):  # up to 30 pages
        if page > 1:
            url = f"https://search.codal.ir/api/search/v2/q?PageNumber={page}&PageSize=100&Category=-1"
            resp = get(url, headers=hdrs)
            if not resp: continue
            try:
                data = json.loads(resp)
                letters = data.get("Letters", [])
            except: continue
        if not letters: break

        new_in_page = 0
        for l in letters:
            code = l.get("LetterCode") or l.get("TracingNo")
            if not code or str(code) in seen: continue
            seen.add(str(code))
            try:
                row = {}
                for col in doc_cols:
                    cl = col.lower(); v = None
                    if "codal" in cl and ("code" in cl or "id" in cl): v = str(code)
                    elif "tracing" in cl: v = l.get("TracingNo")
                    elif "letter" in cl and "code" in cl: v = l.get("LetterCode")
                    elif "symbol" in cl: v = l.get("Symbol")
                    elif "company" in cl and "name" in cl: v = l.get("CompanyName")
                    elif "company" in cl and "id" in cl: v = f"codal:{l.get('Symbol','')}"
                    elif "title" in cl: v = l.get("Title")
                    elif "publish" in cl and "date" in cl: v = l.get("PublishDateTime")
                    elif "url" in cl or "attach" in cl: v = l.get("AttachmentUrl") or l.get("PdfUrl") or l.get("ExcelUrl")
                    elif "period" in cl and "end" in cl: v = l.get("PeriodEndToDate")
                    elif "year" in cl and "end" in cl: v = l.get("YearEndToDate")
                    elif "created" in cl or "ingested" in cl: v = datetime.now().isoformat()
                    elif "evidence" in cl or "raw" in cl:
                        v = json.dumps({k: l.get(k) for k in ["Symbol","CompanyName","Title","PublishDateTime","LetterCode","TracingNo","PeriodEndToDate","YearEndToDate","AttachmentUrl"]}, ensure_ascii=False)
                    row[col] = v
                if not any(v for v in row.values() if v): continue
                cn = ",".join(row.keys()); ph = ",".join(["?"]*len(row))
                cur.execute(f"INSERT OR IGNORE INTO company_documents ({cn}) VALUES ({ph})", list(row.values()))
                if cur.rowcount > 0: new_in_page += 1
            except: pass

        codal_added += new_in_page
        pages_ok = page
        P(f"  page {page}: +{new_in_page} (total {codal_added})")
        if new_in_page == 0 and page >= 5: break
        if codal_added >= 3000: break
        time.sleep(1.2)
        con.commit()
    con.commit()
    P(f"  codal total: {codal_added} ({pages_ok} pages)")

    # ─── ۲. ClientTypeAll ───
    P("\n【۲】 ClientTypeAll — all stocks in ONE request")
    resp = get("http://old.tsetmc.com/tsev2/data/ClientTypeAll.aspx")
    if not resp: P("  ✗ unavailable"); ct_added = 0
    else:
        sym_map = {r["instrument_id"]: r["symbol"] for r in cur.execute("SELECT instrument_id, symbol FROM instruments").fetchall() if r["instrument_id"] and r["symbol"]}
        existing = set(r[0] for r in cur.execute("SELECT instrument_id FROM shareholder_snapshots WHERE source_id='clienttype_all' AND snapshot_date=?", (TS[:8],)).fetchall())
        ct_added = 0; ts_now = datetime.now().isoformat()
        for line in resp.strip().split(";"):
            parts = line.strip().split(",")
            if len(parts) < 9: continue
            try:
                iid = parts[0].strip()
                if not iid or iid in existing: continue
                nums = []
                for p in parts[1:9]:
                    try: nums.append(int(p.strip()) if p.strip() else 0)
                    except: nums.append(0)
                while len(nums) < 8: nums.append(0)
                bc_r, bv_r, sc_r, sv_r, bc_l, bv_l, sc_l, sv_l = nums[:8]
                real_sh = bc_r + sc_r
                legal_sh = bc_l + sc_l
                real_v = bv_r + sv_r
                legal_v = bv_l + sv_l
                tot_v = real_v + legal_v
                real_pct = (real_v / tot_v * 100) if tot_v > 0 else None
                legal_pct = (100 - real_pct) if real_pct is not None else None
                sym = sym_map.get(iid, "")
                cur.execute("""INSERT INTO shareholder_snapshots
                    (symbol, instrument_id, snapshot_date, source_id,
                     real_shareholders, legal_shareholders, real_volume, legal_volume,
                     real_pct, legal_pct, raw_json, fetched_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (sym, iid, TS[:8], "clienttype_all",
                     real_sh, legal_sh, real_v, legal_v,
                     round(real_pct, 2) if real_pct is not None else None,
                     round(legal_pct, 2) if legal_pct is not None else None,
                     line[:2000], ts_now))
                if cur.rowcount > 0: ct_added += 1
            except: pass
        con.commit()
        P(f"  inserted: {ct_added} stocks")

    # ─── ۳. News NLP ───
    P("\n【۳】 News NLP symbol extraction")
    symbols = [r[0] for r in cur.execute("SELECT DISTINCT symbol FROM instruments WHERE symbol IS NOT NULL AND length(symbol)>=2").fetchall()]
    symbols.sort(key=len, reverse=True)
    P(f"  symbols: {len(symbols)}")

    news_no = cur.execute("SELECT news_id, title FROM news_items WHERE symbol_hint IS NULL").fetchall()
    P(f"  news to process: {len(news_no)}")
    nlp_updated = 0; ts_now = datetime.now().isoformat()
    for r in news_no:
        nid, title = r["news_id"], r["title"] or ""
        if not title: continue
        found = []
        for sym in symbols:
            if len(sym) < 2: continue
            if sym in title:
                found.append(sym)
                if len(found) >= 10: break
        if found:
            best = max(found, key=len)
            cur.execute("UPDATE news_items SET symbol_hint=? WHERE news_id=?", (best, nid))
            nlp_updated += 1
    con.commit()
    P(f"  updated: {nlp_updated}")

    # ─── ۴. Summary ───
    P("\n【۴】 Final report")
    P(f"  company_documents: {cur.execute('SELECT COUNT(*) FROM company_documents').fetchone()[0]}")
    P(f"  shareholder_snapshots: {cur.execute('SELECT COUNT(*) FROM shareholder_snapshots').fetchone()[0]}")
    P(f"  news_items: {cur.execute('SELECT COUNT(*) FROM news_items').fetchone()[0]}")
    P(f"  news with symbol: {cur.execute('SELECT COUNT(*) FROM news_items WHERE symbol_hint IS NOT NULL').fetchone()[0]}")

    P("\n  نمونه company_documents (۱۰ اخیر):")
    for r in cur.execute("SELECT symbol, title, publish_date FROM company_documents ORDER BY doc_id DESC LIMIT 10"):
        t = (r["title"] or "")[:60]
        P(f"    {str(r['symbol'] or ''):<15} {t}  {str(r['publish_date'] or '')[:10]}")

    P("\n  نمونه shareholder (clienttype_all):")
    for r in cur.execute("SELECT symbol, real_shareholders, legal_shareholders, real_volume, legal_volume, real_pct, legal_pct FROM shareholder_snapshots WHERE source_id='clienttype_all' AND real_pct IS NOT NULL ORDER BY (real_volume+legal_volume) DESC LIMIT 10"):
        P(f"    {str(r['symbol']):<15} real={r['real_shareholders']} legal={r['legal_shareholders']} | realV={r['real_volume']:.0f} legalV={r['legal_volume']:.0f} | real%={r['real_pct']:.1f} legal%={r['legal_pct']:.1f}")

    P("\n  نمونه news با symbol:")
    for r in cur.execute("SELECT symbol_hint, title FROM news_items WHERE symbol_hint IS NOT NULL LIMIT 10"):
        P(f"    [{r['symbol_hint']:<15}] {r['title'][:70]}")

    P("\n  توزیع shareholder بر اساس source:")
    for r in cur.execute("SELECT source_id, COUNT(*) FROM shareholder_snapshots GROUP BY source_id"):
        P(f"    {r[1]:>6}  {r[0]}")

    P(f"\n  elapsed: {time.time()-t0:.0f}s")

    (OUT / f"b15_report_{TS}.txt").write_text("\n".join(l for l in []))  # placeholder
    con.close()
    P(f"\n✅ B15 COMPLETE")

if __name__ == "__main__":
    main()
