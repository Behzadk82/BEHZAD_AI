#!/usr/bin/env python3
"""B15-FIX: fix company_documents INSERT + pagination + report"""
import sqlite3, sys, os, subprocess, urllib.request, gzip, time, json, hashlib
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch15")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"
HDRS = {"Referer": "https://search.codal.ir/", "Origin": "https://search.codal.ir"}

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
    P(f"═══ B15-FIX — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b15_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b15_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # 1. Schema
    P("\n【۱】 Schema")
    create = cur.execute("SELECT sql FROM sqlite_master WHERE name='company_documents'").fetchone()
    if create: P("  " + create[0][:400].replace("\n", " "))
    notnull = [c["name"] for c in cur.execute("PRAGMA table_info(company_documents)").fetchall() if c["notnull"]]
    P(f"  NOT NULL: {notnull}")

    # 2. Symbol maps
    P("\n【۲】 Symbol maps")
    sym_iid = {r["symbol"]: r["instrument_id"] for r in cur.execute("SELECT symbol, instrument_id FROM instruments WHERE symbol IS NOT NULL")}
    sym_cid = {}
    for r in cur.execute("SELECT company_id FROM company_identity_registry"):
        cid = r["company_id"] or ""
        if cid.startswith("tse:"): sym_cid[cid[4:]] = cid
    P(f"  sym→iid: {len(sym_iid)}  sym→cid: {len(sym_cid)}")

    # 3. Codal probe + first letter test
    P("\n【۳】 Test insert 1 letter")
    resp = get("https://search.codal.ir/api/search/v2/q?PageNumber=1&PageSize=20&Category=-1", HDRS)
    if not resp: sys.exit("  ✗ codal unreachable")
    data = json.loads(resp)
    letters = data.get("Letters", [])
    P(f"  Total={data.get('Total')} Page={data.get('Page')} letters={len(letters)}")
    if not letters: sys.exit("no letters")

    l0 = letters[0]
    code = str(l0.get("LetterCode") or l0.get("TracingNo") or "")
    sym = (l0.get("Symbol") or "").strip()
    title = (l0.get("Title") or "").strip()
    publish = l0.get("PublishDateTime_Gregorian") or l0.get("PublishDateTime") or ""
    url_att = l0.get("AttachmentUrl") or l0.get("PdfUrl") or ""

    P(f"  letter: code={code[:30]} sym={sym} publish={publish[:30]}")
    P(f"  title: {title[:70]}")

    iid = sym_iid.get(sym)
    cid = sym_cid.get(sym)
    P(f"  iid={iid}  cid={cid}")

    row = {
        "instrument_id": iid,
        "symbol": sym or None,
        "document_type": title[:50] if title else None,
        "title": title[:500] if title else None,
        "published_at": publish[:100] if publish else None,
        "url": url_att[:500] if url_att else None,
        "source_id": "codal_search",
        "fetched_at": datetime.now().isoformat(),
        "raw_json": json.dumps(l0, ensure_ascii=False)[:5000],
        "content_hash": hashlib.sha256(f"{sym}|{title}|{publish}|{code}".encode()).hexdigest(),
        "company_id": cid,
        "identity_resolution_status": "pending" if iid else "unresolved",
        "identity_evidence_json": json.dumps({"codal_code": code, "symbol": sym}),
    }

    cn = ",".join(row.keys()); ph = ",".join(["?"]*len(row))
    try:
        cur.execute(f"INSERT INTO company_documents ({cn}) VALUES ({ph})", list(row.values()))
        con.commit()
        P(f"  INSERT ✓ rowcount={cur.rowcount}")
    except Exception as e:
        P(f"  INSERT ERR: {e}")
        P(f"  trying with OR IGNORE...")
        try:
            cur.execute(f"INSERT OR IGNORE INTO company_documents ({cn}) VALUES ({ph})", list(row.values()))
            con.commit()
            P(f"  OR IGNORE rowcount={cur.rowcount}")
            if cur.rowcount == 0:
                sys.exit("  STOP: constraint violation — check NOT NULL / FK")
        except Exception as e2:
            P(f"  ERR2: {e2}")
            sys.exit("  STOP")

    # 4. Massive scrape
    P("\n【۴】 Massive scrape (20 pages × 20 letters = 400)")
    seen = set()
    inserted = 0; failed = 0; first_err = None

    for page in range(1, 21):
        if page > 1:
            resp = get(f"https://search.codal.ir/api/search/v2/q?PageNumber={page}&PageSize=20&Category=-1", HDRS)
            if not resp: continue
            try: data = json.loads(resp)
            except: continue
            letters = data.get("Letters", [])
        if not letters: break

        page_new = 0
        for l in letters:
            c2 = str(l.get("LetterCode") or l.get("TracingNo") or "")
            if not c2 or c2 in seen: continue
            seen.add(c2)
            s2 = (l.get("Symbol") or "").strip()
            t2 = (l.get("Title") or "").strip()
            p2 = l.get("PublishDateTime_Gregorian") or l.get("PublishDateTime") or ""
            u2 = l.get("AttachmentUrl") or l.get("PdfUrl") or ""
            i2 = sym_iid.get(s2)
            cid2 = sym_cid.get(s2)
            row2 = {
                "instrument_id": i2,
                "symbol": s2 or None,
                "document_type": t2[:50] if t2 else None,
                "title": t2[:500] if t2 else None,
                "published_at": p2[:100] if p2 else None,
                "url": u2[:500] if u2 else None,
                "source_id": "codal_search",
                "fetched_at": datetime.now().isoformat(),
                "raw_json": json.dumps(l, ensure_ascii=False)[:5000],
                "content_hash": hashlib.sha256(f"{s2}|{t2}|{p2}|{c2}".encode()).hexdigest(),
                "company_id": cid2,
                "identity_resolution_status": "pending" if i2 else "unresolved",
                "identity_evidence_json": json.dumps({"codal_code": c2, "symbol": s2}),
            }
            try:
                cn2 = ",".join(row2.keys()); ph2 = ",".join(["?"]*len(row2))
                cur.execute(f"INSERT OR IGNORE INTO company_documents ({cn2}) VALUES ({ph2})", list(row2.values()))
                if cur.rowcount > 0: page_new += 1
            except Exception as e:
                failed += 1
                if not first_err: first_err = str(e)
        con.commit()
        inserted += page_new
        P(f"  page {page}: +{page_new} (total {inserted})")
        if page_new == 0 and page >= 3: break
        time.sleep(1.0)

    P(f"  inserted: {inserted}  failed: {failed}")
    if first_err: P(f"  first error: {first_err}")

    # 5. Fixed report
    P("\n【۵】 Final report")
    P(f"  company_documents: {cur.execute('SELECT COUNT(*) FROM company_documents').fetchone()[0]}")
    P(f"  shareholder_snapshots: {cur.execute('SELECT COUNT(*) FROM shareholder_snapshots').fetchone()[0]}")
    P(f"  news_items: {cur.execute('SELECT COUNT(*) FROM news_items').fetchone()[0]}")

    P("\n  نمونه company_documents (۱۰ اخیر):")
    for r in cur.execute("SELECT symbol, title, published_at FROM company_documents ORDER BY document_id DESC LIMIT 10"):
        t = (r["title"] or "")[:55]
        pd = (r["published_at"] or "")[:10]
        P(f"    {str(r['symbol'] or '?'):<15} {t}  {pd}")

    P("\n  توزیع identity_resolution_status:")
    for r in cur.execute("SELECT identity_resolution_status, COUNT(*) FROM company_documents GROUP BY identity_resolution_status"):
        P(f"    {r[1]:>6}  {r[0]}")

    P(f"\n  elapsed: {time.time()-t0:.0f}s")
    con.close()
    P(f"\n✅ B15-FIX COMPLETE")

if __name__ == "__main__":
    main()
