#!/usr/bin/env python3
"""B16: Massive codal + resolve symbols + CBI rate"""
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

def get(url, headers=None, timeout=20):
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
    P(f"═══ B16 — {TS} ═══")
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

    # Load or init checkpoint
    if CHECKPOINT.exists():
        cp = json.loads(CHECKPOINT.read_text())
        P(f"  checkpoint: last_page={cp.get('last_page', 1)} inserted={cp.get('total', 0)}")
    else:
        cp = {"last_page": 0, "total": 0, "hashes": []}

    # 1. Build symbol maps
    P("\n【۱】 Symbol maps")
    sym_iid = {r["symbol"]: r["instrument_id"] for r in cur.execute("SELECT symbol, instrument_id FROM instruments WHERE symbol IS NOT NULL") if r["symbol"]}
    sym_cid = {}
    for r in cur.execute("SELECT company_id FROM company_identity_registry"):
        cid = r["company_id"] or ""
        if cid.startswith("tse:"): sym_cid[cid[4:]] = cid
    P(f"  sym→iid: {len(sym_iid)}  sym→cid: {len(sym_cid)}")

    # Also build reverse alias map (from instrument_identity_aliases)
    alias_map = {}
    for r in cur.execute("SELECT instrument_id, alias_value FROM instrument_identity_aliases WHERE namespace='codal_symbol' OR namespace='codal_tracing' OR alias_value LIKE 'IRO%'"):
        if r["alias_value"]:
            alias_map[r["alias_value"]] = r["instrument_id"]
    P(f"  alias_map: {len(alias_map)}")

    # 2. Analyze unresolved
    P("\n【۲】 Analyze unresolved (95)")
    unresolved = cur.execute("SELECT document_id, symbol, title FROM company_documents WHERE identity_resolution_status='unresolved' LIMIT 30").fetchall()
    unres_symbols = set()
    for r in unresolved:
        if r["symbol"]: unres_symbols.add(r["symbol"])
    P(f"  distinct unresolved symbols (sample 30): {len(unres_symbols)}")
    P(f"  sample: {list(unres_symbols)[:10]}")

    # Try to match unresolved symbols against all instruments (including ETF)
    P("\n【۳】 Try match against all instruments + aliases")
    matched = 0
    still_unres = []
    for sym in unres_symbols:
        # Try alias_map first
        if sym in alias_map:
            matched += 1
            continue
        # Try exact instrument match (was it ETF?)
        row = cur.execute("SELECT instrument_id FROM instruments WHERE symbol=? LIMIT 1", (sym,)).fetchone()
        if row:
            matched += 1
            continue
        still_unres.append(sym)
    P(f"  matched: {matched}, still unresolved: {len(still_unres)}")
    if still_unres:
        P(f"  still unres sample: {still_unres[:10]}")

    # 4. Massive Codal scrape — 200 pages
    P("\n【۴】 Massive codal scrape (200 pages)")
    seen = set(cp.get("hashes", []))
    P(f"  seen hashes: {len(seen)}")

    inserted_total = 0
    dup_count = 0
    err_count = 0
    pages_done = 0
    consecutive_empty = 0

    start_page = cp.get("last_page", 0) + 1
    for page in range(start_page, 301):
        resp = get(f"https://search.codal.ir/api/search/v2/q?PageNumber={page}&PageSize=20&Category=-1", HDRS)
        if not resp:
            err_count += 1
            if err_count >= 5: P(f"  page {page}: 5 errors → stop"); break
            time.sleep(2)
            continue

        try:
            data = json.loads(resp)
            letters = data.get("Letters", [])
        except: 
            err_count += 1; continue
        if not letters:
            consecutive_empty += 1
            if consecutive_empty >= 3: P(f"  empty pages ×3 → stop"); break
            continue
        consecutive_empty = 0

        page_new = 0; page_dup = 0; page_err = 0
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
            if chash in seen:
                page_dup += 1; dup_count += 1; continue
            seen.add(chash)
            row = {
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
                if cur.rowcount > 0: page_new += 1; inserted_total += 1
                else: page_err += 1
            except Exception as e:
                page_err += 1
                if page_err <= 2: P(f"  err: {e}")
        con.commit()
        pages_done += 1
        if page % 10 == 0 or page_new > 10:
            P(f"  page {page}: +{page_new} (total {inserted_total}, dup {dup_count}, err {page_err})")

        # checkpoint every 10 pages
        if page % 10 == 0:
            cp["last_page"] = page
            cp["total"] = cp.get("total", 0) + inserted_total
            cp["hashes"] = list(seen)[-5000:]  # keep last 5000
            CHECKPOINT.write_text(json.dumps(cp))

        if inserted_total >= 3000: break
        time.sleep(0.8)

    # Final checkpoint
    cp["last_page"] = page
    cp["total"] = cp.get("total", 0) + inserted_total
    CHECKPOINT.write_text(json.dumps(cp))

    P(f"  pages done: {pages_done}  inserted: {inserted_total}  dup: {dup_count}  err: {err_count}")

    # 5. CBI rate extraction
    P("\n【۵】 CBI rate")
    resp = get("https://www.cbi.ir/")
    if resp:
        # Try to extract USD rate
        import re
        # CBI has rates in various formats; try common patterns
        patterns = [
            r'دلار[^۰-۹0-9]{0,20}([۰-۹0-9,\.]+)',
            r'USD[^0-9]{0,10}([0-9,\.]+)',
        ]
        found_rate = None
        for pat in patterns:
            m = re.search(pat, resp)
            if m: found_rate = m.group(1); break
        P(f"  response: {len(resp)}c")
        P(f"  USD rate found: {found_rate}")
        if found_rate:
            try:
                val = float(found_rate.replace(",", ""))
                cur.execute("""INSERT OR IGNORE INTO macro_series
                    (series_code, series_name, date, value, unit, source_id, fetched_at)
                    VALUES (?,?,?,?,?,?,?)""",
                    ("USD_IRR_CBI", "USD/IRR (CBI)", TS[:8], val, "IRR", "cbi.ir", datetime.now().isoformat()))
                con.commit()
                P(f"  inserted: USD_IRR = {val}")
            except Exception as e:
                P(f"  parse err: {e}")
    else:
        P("  ✗ CBI unreachable")

    # 6. Summary
    P("\n【۶】 Final report")
    P(f"  company_documents: {cur.execute('SELECT COUNT(*) FROM company_documents').fetchone()[0]}")
    P(f"  shareholder_snapshots: {cur.execute('SELECT COUNT(*) FROM shareholder_snapshots').fetchone()[0]}")
    P(f"  news_items: {cur.execute('SELECT COUNT(*) FROM news_items').fetchone()[0]}")
    P(f"  macro_series: {cur.execute('SELECT COUNT(*) FROM macro_series').fetchone()[0]}")

    P("\n  توزیع company_documents:")
    for r in cur.execute("SELECT identity_resolution_status, COUNT(*) FROM company_documents GROUP BY identity_resolution_status"):
        P(f"    {r[1]:>6}  {r[0]}")

    P("\n  توزیع macro_series:")
    for r in cur.execute("SELECT series_code, date, value, unit FROM macro_series"):
        P(f"    {r['series_code']:<20} {r['date']} = {r['value']} {r['unit']}")

    P("\n  نمونه ۵ کدال اخیر:")
    for r in cur.execute("SELECT symbol, title, published_at FROM company_documents ORDER BY document_id DESC LIMIT 5"):
        P(f"    {str(r['symbol'] or '?'):<15} {(r['title'] or '')[:50]} {(r['published_at'] or '')[:10]}")

    P(f"\n  elapsed: {time.time()-t0:.0f}s")
    con.close()
    P(f"\n✅ B16 COMPLETE")
    P(f"  resume from page: {cp['last_page']}")


if __name__ == "__main__":
    main()
