#!/usr/bin/env python3
"""B16-FIX: slower codal + retry + proper report"""
import sqlite3, sys, os, subprocess, urllib.request, gzip, time, json, hashlib
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch16")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"
HDRS = {"Referer": "https://search.codal.ir/", "Origin": "https://search.codal.ir"}
CHECKPOINT = OUT / "codal_checkpoint.json"

def P(s=""): print(s, flush=True)

def get(url, headers=None, timeout=25):
    try:
        h = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate",
             "Accept": "application/json, text/plain, */*"}
        if headers: h.update(headers)
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except Exception as e:
        return None

def get_with_retry(url, headers=None, timeout=25, retries=3, base_delay=3):
    for attempt in range(retries):
        r = get(url, headers, timeout)
        if r: return r
        time.sleep(base_delay * (attempt + 1))
    return None


def main():
    t0 = time.time()
    P(f"═══ B16-FIX — {TS} ═══")
    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "b16_"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "b16_" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")
    P("  process ✓")

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # 1. macro_series schema
    P("\n【۱】 macro_series schema")
    for c in cur.execute("PRAGMA table_info(macro_series)").fetchall():
        P(f"    {c['name']:<25} {c['type']}  notnull={c['notnull']}")
    ms_cols = [c["name"] for c in cur.execute("PRAGMA table_info(macro_series)").fetchall()]
    P(f"  cols: {ms_cols}")

    # 2. Symbol maps
    P("\n【۲】 Symbol maps")
    sym_iid = {r["symbol"]: r["instrument_id"] for r in cur.execute("SELECT symbol, instrument_id FROM instruments WHERE symbol IS NOT NULL") if r["symbol"]}
    sym_cid = {}
    for r in cur.execute("SELECT company_id FROM company_identity_registry"):
        cid = r["company_id"] or ""
        if cid.startswith("tse:"): sym_cid[cid[4:]] = cid
    alias_map = {}
    for r in cur.execute("SELECT instrument_id, alias_value FROM instrument_identity_aliases WHERE alias_value IS NOT NULL"):
        if r["alias_value"]: alias_map[r["alias_value"]] = r["instrument_id"]
    P(f"  sym→iid: {len(sym_iid)}  sym→cid: {len(sym_cid)}  alias: {len(alias_map)}")

    # 3. Load checkpoint
    if CHECKPOINT.exists():
        cp = json.loads(CHECKPOINT.read_text())
        P(f"\n【۳】 Checkpoint: last_page={cp.get('last_page', 0)}, total={cp.get('total', 0)}")
    else:
        cp = {"last_page": 0, "total": 0}
        P("\n【۳】 No checkpoint — starting from page 1")

    # 4. Codal scrape with slow rate
    P("\n【۴】 Codal scrape (slow, 10 pages first test)")
    P(f"  delay: 2.5s per page, retry 3x on error, stop after 5 consecutive fails")

    # preload existing hashes to avoid dup
    existing_hashes = set(r[0] for r in cur.execute("SELECT content_hash FROM company_documents").fetchall())
    P(f"  existing hashes: {len(existing_hashes)}")

    inserted = 0
    dup = 0
    err_pages = 0
    ok_pages = 0
    consec_err = 0
    start_page = cp.get("last_page", 0) + 1
    max_pages = 200

    for page in range(start_page, start_page + max_pages):
        url = f"https://search.codal.ir/api/search/v2/q?PageNumber={page}&PageSize=20&Category=-1"
        resp = get_with_retry(url, HDRS, timeout=25, retries=3, base_delay=3)
        if not resp:
            err_pages += 1; consec_err += 1
            P(f"  page {page}: ✗ (err {consec_err})")
            if consec_err >= 5:
                P(f"  5 consecutive errors → stop")
                break
            time.sleep(5)
            continue
        consec_err = 0
        try:
            data = json.loads(resp)
            letters = data.get("Letters", [])
        except Exception as e:
            err_pages += 1
            P(f"  page {page}: parse err {e}")
            continue
        if not letters:
            P(f"  page {page}: empty → stop")
            break
        ok_pages += 1

        page_new = 0; page_dup = 0
        for l in letters:
            c2 = str(l.get("LetterCode") or l.get("TracingNo") or "")
            if not c2: continue
            s2 = (l.get("Symbol") or "").strip()
            t2 = (l.get("Title") or "").strip()
            p2 = l.get("PublishDateTime_Gregorian") or l.get("PublishDateTime") or ""
            u2 = l.get("AttachmentUrl") or l.get("PdfUrl") or ""
            i2 = sym_iid.get(s2) or alias_map.get(s2)
            cid2 = sym_cid.get(s2)
            chash = hashlib.sha256(f"{c2}|{s2}|{t2}|{p2}".encode()).hexdigest()
            if chash in existing_hashes:
                page_dup += 1; dup += 1; continue
            existing_hashes.add(chash)
            row = {
                "document_id": str(c2),  # PK
                "instrument_id": i2,
                "symbol": s2 or None,
                "document_type": t2[:50] if t2 else "unknown",
                "title": t2[:500] if t2 else "",
                "published_at": p2[:100] if p2 else None,
                "url": u2[:500] if u2 else None,
                "source_id": "codal_search",
                "fetched_at": datetime.now().isoformat(),
                "raw_json": json.dumps(l, ensure_ascii=False)[:5000],
                "content_hash": chash,
                "company_id": cid2,
                "identity_resolution_status": "pending" if i2 else "unresolved",
                "identity_evidence_json": json.dumps({"codal_code": c2, "symbol": s2}),
            }
            try:
                cn = ",".join(row.keys()); ph = ",".join(["?"]*len(row))
                cur.execute(f"INSERT OR IGNORE INTO company_documents ({cn}) VALUES ({ph})", list(row.values()))
                if cur.rowcount > 0: page_new += 1; inserted += 1
            except Exception as e:
                pass

        con.commit()
        if page % 5 == 0 or page_new > 5:
            P(f"  page {page}: +{page_new} (dup {page_dup})  total={inserted}")
        cp["last_page"] = page
        cp["total"] = cp.get("total", 0) + page_new
        if page % 10 == 0:
            CHECKPOINT.write_text(json.dumps(cp))
        time.sleep(2.5)  # slow rate

    CHECKPOINT.write_text(json.dumps(cp))
    P(f"  ok_pages={ok_pages}  err_pages={err_pages}  inserted={inserted}  dup={dup}")

    # 5. Summary
    P("\n【۵】 Final report")
    P(f"  company_documents: {cur.execute('SELECT COUNT(*) FROM company_documents').fetchone()[0]}")
    P(f"  shareholder_snapshots: {cur.execute('SELECT COUNT(*) FROM shareholder_snapshots').fetchone()[0]}")
    P(f"  news_items: {cur.execute('SELECT COUNT(*) FROM news_items').fetchone()[0]}")
    P(f"  macro_series: {cur.execute('SELECT COUNT(*) FROM macro_series').fetchone()[0]}")

    P("\n  توزیع company_documents:")
    for r in cur.execute("SELECT identity_resolution_status, COUNT(*) FROM company_documents GROUP BY identity_resolution_status"):
        P(f"    {r[1]:>6}  {r[0]}")

    if ms_cols:
        P(f"\n  macro_series sample (latest 5):")
        # safe column list — use what exists
        try:
            for r in cur.execute("SELECT * FROM macro_series LIMIT 5"):
                d = dict(r)
                P(f"    {d}")
        except Exception as e:
            P(f"    err: {e}")

    P("\n  نمونه ۵ کدال اخیر:")
    for r in cur.execute("SELECT symbol, title, published_at FROM company_documents ORDER BY document_id DESC LIMIT 5"):
        P(f"    {str(r['symbol'] or '?'):<15} {(r['title'] or '')[:55]} {(r['published_at'] or '')[:10]}")

    P(f"\n  elapsed: {time.time()-t0:.0f}s")
    P(f"  checkpoint: page {cp['last_page']}, total {cp['total']}")
    P(f"  → run again to continue from page {cp['last_page']+1}")
    con.close()
    P(f"\n✅ B16-FIX COMPLETE")


if __name__ == "__main__":
    main()
