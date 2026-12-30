#!/usr/bin/env python3
"""B4-COMPLETE: همه سهام‌های واقعی → company + link یکجا + codal enrichment"""
import sqlite3, json, sys, subprocess, urllib.request, gzip, time
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch4")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"
RATE_SLEEP = 1.5

lines = []
def P(s=""): print(s, flush=True); lines.append(s)

def http_get(url, timeout=30):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except: return None

P(f"═══ B4-COMPLETE — {TS} ═══")

P("\n【۰】 Process check")
r = subprocess.run(["bash","-c","ps aux 2>/dev/null | grep -E 'sqlite3|b4_' | grep -v grep | grep -v b4_complete"], capture_output=True, text=True)
if r.stdout.strip(): P(r.stdout); sys.exit("STOP")
P("  ✓")

con = sqlite3.connect(str(MAIN), timeout=120)
con.execute("PRAGMA journal_mode=WAL")
con.execute("PRAGMA synchronous=NORMAL")
con.execute("PRAGMA busy_timeout=60000")
con.row_factory = sqlite3.Row
cur = con.cursor()

# ۱. همه سهام‌های واقعی از instruments
P("\n【۱】 همه سهام‌های واقعی (از instruments)")
stocks = cur.execute("""
    SELECT instrument_id, symbol, name, isin, instrument_type, market
    FROM instruments
    WHERE instrument_type LIKE 'سهام%'
    ORDER BY symbol
""").fetchall()
P(f"  stocks: {len(stocks)}")
if stocks:
    P(f"  sample: {stocks[0]['symbol']} | {stocks[0]['instrument_type']} | {stocks[0]['name']}")

# ۲. یکجا company_identity_registry
P("\n【۲】 company_identity_registry — همه یکجا")
companies_added = 0
for s in stocks:
    sym = (s["symbol"] or "").strip()
    if not sym: continue
    company_id = f"tse:{sym}"
    cname = (s["name"] or sym).strip()
    evidence = {"symbol": sym, "name": cname, "isin": s["isin"],
                "instrument_type": s["instrument_type"],
                "source": "instruments_bulk"}
    try:
        cur.execute("""
            INSERT OR IGNORE INTO company_identity_registry
            (company_id, canonical_name, country_code, identity_status,
             evidence_json, created_at, updated_at)
            VALUES (?, ?, 'IR', 'provisional', ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """, (company_id, cname, json.dumps(evidence, ensure_ascii=False)))
        if cur.rowcount > 0: companies_added += 1
    except Exception as e:
        pass
con.commit()
P(f"  added: {companies_added}")
P(f"  total: {cur.execute('SELECT COUNT(*) FROM company_identity_registry').fetchone()[0]}")

# ۳. یکجا instrument_company_links
P("\n【۳】 instrument_company_links — همه یکجا")
links_added = 0
for s in stocks:
    sym = (s["symbol"] or "").strip()
    if not sym: continue
    company_id = f"tse:{sym}"
    try:
        cur.execute("""
            INSERT OR IGNORE INTO instrument_company_links
            (instrument_id, company_id, relationship_type, valid_from,
             evidence_json, created_at)
            VALUES (?, ?, 'symbol_link', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP)
        """, (s["instrument_id"], company_id,
              json.dumps({"symbol": sym, "method": "instrument_bulk"})))
        if cur.rowcount > 0: links_added += 1
    except: pass
con.commit()
P(f"  added: {links_added}")
P(f"  total: {cur.execute('SELECT COUNT(*) FROM instrument_company_links').fetchone()[0]}")

# ۴. کدال enrichment
P("\n【۴】 کدال enrichment — ۲۰ صفحه × ۱۰۰")
def fetch_page(n):
    u = f"https://search.codal.ir/api/search/v2/q?PageNumber={n}&PageSize=100&Category=-1"
    txt = http_get(u, 30)
    if not txt: return None
    try: return json.loads(txt)
    except: return None

codal_data = {}
page_ok = 0
for n in range(1, 21):
    time.sleep(RATE_SLEEP)
    pg = fetch_page(n)
    if not pg:
        P(f"  page {n}: fail"); break
    ls = pg.get("Letters", [])
    if not ls: break
    page_ok = n
    for l in ls:
        sym = (l.get("Symbol") or "").strip()
        if not sym: continue
        if sym not in codal_data:
            codal_data[sym] = {
                "name": (l.get("CompanyName") or "").strip(),
                "symbol": sym,
                "letter_code": l.get("LetterCode"),
                "tracing_no": l.get("TracingNo"),
                "publish": l.get("PublishDateTime"),
            }
    if n == 1 or n % 5 == 0:
        P(f"  page {n}: symbols={len(codal_data)}")

P(f"  pages fetched: {page_ok}")
P(f"  codal unique symbols: {len(codal_data)}")

# ۵. Enrichment UPDATE
P("\n【۵】 Enrichment — به‌روز canonical_name از کدال")
updated = 0
not_found = []
for sym, data in codal_data.items():
    cid = f"tse:{sym}"
    name_new = data["name"]
    if not name_new: continue
    r = cur.execute("SELECT canonical_name, evidence_json FROM company_identity_registry WHERE company_id=?", (cid,)).fetchone()
    if not r:
        not_found.append(sym); continue
    if name_new == r["canonical_name"]: continue
    try:
        ev = r["evidence_json"] or "{}"
        try:
            ev_d = json.loads(ev)
        except:
            ev_d = {}
        ev_d["codal_name"] = name_new
        ev_d["codal_letter_code"] = data["letter_code"]
        ev_d["codal_tracing_no"] = data["tracing_no"]
        cur.execute("""
            UPDATE company_identity_registry
            SET canonical_name=?, evidence_json=?, updated_at=CURRENT_TIMESTAMP
            WHERE company_id=?
        """, (name_new, json.dumps(ev_d, ensure_ascii=False), cid))
        updated += 1
    except Exception as e:
        pass
con.commit()
P(f"  updated: {updated}")
P(f"  codal symbols not in our stocks: {len(not_found)}")
if not_found:
    P(f"  sample not_found: {not_found[:10]}")

# ۶. خلاصه
P("\n【۶】 Final report")
P(f"  company_identity_registry: {cur.execute('SELECT COUNT(*) FROM company_identity_registry').fetchone()[0]}")
P(f"  instrument_company_links:  {cur.execute('SELECT COUNT(*) FROM instrument_company_links').fetchone()[0]}")

P("\n  نمونه شرکت‌ها (با نام کدالی):")
for r in cur.execute("""
    SELECT company_id, canonical_name
    FROM company_identity_registry
    WHERE updated_at > created_at OR length(canonical_name) > 5
    ORDER BY updated_at DESC LIMIT 5
"""):
    P(f"    {r['company_id']:<20} {r['canonical_name']}")

P("\n  نمونه لینک‌ها:")
for r in cur.execute("""
    SELECT l.company_id, i.symbol, i.instrument_type
    FROM instrument_company_links l
    JOIN instruments i ON i.instrument_id = l.instrument_id
    LIMIT 5
"""):
    P(f"    {r['symbol']:<15} {r['instrument_type']:<25} → {r['company_id']}")

# ۷. توزیع instrument_type برای تأیید
P("\n【۷】 توزیع سهام‌ها")
for r in cur.execute("""
    SELECT i.instrument_type, COUNT(*) as n
    FROM instrument_company_links l
    JOIN instruments i ON i.instrument_id = l.instrument_id
    GROUP BY i.instrument_type ORDER BY n DESC
"""):
    P(f"    {r['n']:>5}  {r['instrument_type']}")

con.commit(); con.close()

sha_main = subprocess.run(["sha256sum", str(MAIN)], capture_output=True, text=True).stdout.split()[0]
P(f"\n  SHA main: {sha_main}")

(OUT / f"b4_complete_report_{TS}.txt").write_text("\n".join(lines))
P(f"\n✅ B4-COMPLETE")
P(f"  company: {companies_added} added, {updated} enriched")
P(f"  link:    {links_added} added")
P(f"  ⚠ هیچ بکاپی گرفته نشد (فقط INSERT/UPDATE روی جداول خالی)")
