#!/usr/bin/env python3
"""
B4 — CODAL COMPLETE
- Fetch latest 2000 codal letters (paginated, rate-limited)
- Extract unique companies → company_identity_registry
- Link to instruments by symbol → instrument_company_links
- Insert letter metadata → company_documents (schema-aware)
- Report only, no backup (only INSERTs), no integrity (skip slow)
"""
import sqlite3, json, sys, subprocess, urllib.request, gzip, time
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch4")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"
PAGES = 20
PAGE_SIZE = 100
RATE_SLEEP = 2.0

lines = []
def P(s=""):
    print(s, flush=True); lines.append(s)

def http_get(url, timeout=30):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except Exception as e:
        return None

def fetch_page(n):
    u = f"https://search.codal.ir/api/search/v2/q?PageNumber={n}&PageSize={PAGE_SIZE}&Category=-1"
    txt = http_get(u, 30)
    if not txt: return None
    try: return json.loads(txt)
    except: return None

P(f"═══ B4 CODAL — {TS} ═══")

P("\n【۰】 Process check")
r = subprocess.run(["bash","-c","ps aux 2>/dev/null | grep -E 'sqlite3|b3fix|b4_' | grep -v grep | grep -v b4_codal"], capture_output=True, text=True)
if r.stdout.strip(): P(r.stdout); sys.exit("STOP")
P("  ✓")

P("\n【۱】 Probe codal API")
p1 = fetch_page(1)
if not p1: sys.exit("FAIL: codal unavailable")
P(f"  Total available: {p1.get('Total')}")
P(f"  Page 1 returned: {len(p1.get('Letters',[]))}")
ls = p1.get("Letters", [])
if ls:
    P(f"  letter keys: {list(ls[0].keys())}")
    P(f"  sample: {json.dumps({k: ls[0][k] for k in list(ls[0].keys())[:8]}, ensure_ascii=False)[:400]}")

P("\n【۲】 Schema discovery")
con = sqlite3.connect(str(MAIN), timeout=120)
con.row_factory = sqlite3.Row
cur = con.cursor()

for t in ["company_identity_registry","instrument_company_links","company_documents"]:
    cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})").fetchall()]
    nn = [c[1] for c in cur.execute(f"PRAGMA table_info({t})").fetchall() if c[3] and c[4] is None and not c[5]]
    P(f"  {t}:")
    P(f"    cols: {cols}")
    P(f"    NOT NULL: {nn}")

P("\n【۳】 Fetch letters across pages")
all_letters = []
for n in range(1, PAGES + 1):
    time.sleep(RATE_SLEEP)
    pg = fetch_page(n)
    if not pg: P(f"  page {n}: FAIL"); continue
    ls = pg.get("Letters", [])
    if not ls: P(f"  page {n}: empty → stop"); break
    all_letters.extend(ls)
    if n == 1 or n % 5 == 0:
        P(f"  page {n}: +{len(ls)} (total {len(all_letters)})")
P(f"  total letters: {len(all_letters)}")

P("\n【۴】 Extract unique companies")
companies = {}
for l in all_letters:
    sym = (l.get("Symbol") or "").strip()
    name = (l.get("CompanyName") or "").strip()
    if sym and sym not in companies:
        companies[sym] = {"name": name, "letter_sample": l}
P(f"  unique symbols: {len(companies)}")

P("\n【۵】 Insert companies → company_identity_registry")
companies_added = 0
for sym, data in companies.items():
    company_id = f"codal:{sym}"
    try:
        cur.execute("""
            INSERT OR IGNORE INTO company_identity_registry
            (company_id, canonical_name, country_code, identity_status, evidence_json, created_at, updated_at)
            VALUES (?, ?, 'IR', 'provisional', ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """, (company_id, data["name"] or sym, json.dumps({
            "symbol": sym, "name": data["name"], "source": "codal_search"
        }, ensure_ascii=False)))
        if cur.rowcount > 0:
            companies_added += 1
    except Exception as e:
        P(f"  err {sym}: {e}")
con.commit()
P(f"  added: {companies_added}")

P("\n【۶】 Link to instruments → instrument_company_links")
links_added = 0
unmatched = []
for sym, data in companies.items():
    r = cur.execute("SELECT instrument_id FROM instruments WHERE symbol = ? LIMIT 1", (sym,)).fetchone()
    if not r:
        unmatched.append(sym); continue
    try:
        cur.execute("""
            INSERT OR IGNORE INTO instrument_company_links
            (instrument_id, company_id, relationship_type, valid_from, evidence_json, created_at)
            VALUES (?, ?, 'symbol_link', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP)
        """, (r["instrument_id"], f"codal:{sym}", json.dumps({
            "symbol": sym, "method": "symbol_exact"
        }, ensure_ascii=False)))
        if cur.rowcount > 0:
            links_added += 1
    except Exception as e:
        P(f"  link err {sym}: {e}")
con.commit()
P(f"  links added: {links_added}")
P(f"  unmatched symbols: {len(unmatched)}")
if unmatched: P(f"    sample: {unmatched[:10]}")

P("\n【۷】 Insert letter metadata → company_documents")
doc_cols = [c[1] for c in cur.execute("PRAGMA table_info(company_documents)").fetchall()]
P(f"  cols: {doc_cols}")

# Discover column mapping dynamically
def map_letter(l):
    row = {}
    for col in doc_cols:
        cl = col.lower()
        v = None
        if "codal" in cl and ("id" in cl or "code" in cl): v = l.get("LetterCode") or l.get("TracingNo")
        elif "tracing" in cl: v = l.get("TracingNo")
        elif "letter" in cl and "code" in cl: v = l.get("LetterCode")
        elif "symbol" in cl: v = l.get("Symbol")
        elif "company" in cl and "name" in cl: v = l.get("CompanyName")
        elif "company" in cl and "id" in cl: v = f"codal:{l.get('Symbol','')}"
        elif "title" in cl: v = l.get("Title")
        elif "publish" in cl and "date" in cl: v = l.get("PublishDateTime")
        elif "publish" in cl and "date" in cl and "greg" in cl: v = l.get("PublishDateTime_Gregorian")
        elif "greg" in cl and "date" in cl: v = l.get("PublishDateTime_Gregorian")
        elif "url" in cl: v = l.get("AttachmentUrl") or l.get("PdfUrl") or l.get("ExcelUrl")
        elif "attach" in cl: v = l.get("AttachmentUrl")
        elif "doc_type" in cl or "type" in cl: v = l.get("Title")
        elif "period" in cl and "end" in cl: v = l.get("PeriodEndToDate")
        elif "year" in cl and "end" in cl: v = l.get("YearEndToDate")
        elif "estimate" in cl: v = 1 if l.get("IsEstimate") else 0
        elif "audit" in cl: v = 0 if l.get("IsNotAudited") else 1
        elif "created" in cl or "ingested" in cl: v = datetime.now().isoformat()
        elif "evidence" in cl: v = json.dumps({k: l.get(k) for k in ["Symbol","CompanyName","Title","PublishDateTime","LetterCode","TracingNo"] if l.get(k)}, ensure_ascii=False)
        elif "raw" in cl: v = json.dumps(l, ensure_ascii=False)
        row[col] = v
    return row

docs_added = 0
docs_errors = 0
for l in all_letters[:1500]:
    try:
        row = map_letter(l)
        if not any(v is not None for v in row.values()):
            continue
        cn = ",".join(row.keys()); ph = ",".join(["?"]*len(row))
        cur.execute(f"INSERT OR IGNORE INTO company_documents ({cn}) VALUES ({ph})", list(row.values()))
        if cur.rowcount > 0:
            docs_added += 1
    except Exception as e:
        docs_errors += 1
        if docs_errors <= 3:
            P(f"  doc err: {e}")
con.commit()
P(f"  docs added: {docs_added}, errors: {docs_errors}")

P("\n【۸】 Final report")
P(f"  company_identity_registry: {cur.execute('SELECT COUNT(*) FROM company_identity_registry').fetchone()[0]}")
P(f"  instrument_company_links:  {cur.execute('SELECT COUNT(*) FROM instrument_company_links').fetchone()[0]}")
P(f"  company_documents:         {cur.execute('SELECT COUNT(*) FROM company_documents').fetchone()[0]}")
P(f"\n  sample companies:")
for r in cur.execute("SELECT company_id, canonical_name FROM company_identity_registry LIMIT 5"):
    P(f"    {r['company_id']:<30} {r['canonical_name']}")
P(f"\n  sample links:")
for r in cur.execute("""
    SELECT l.instrument_id, l.company_id, i.symbol
    FROM instrument_company_links l
    LEFT JOIN instruments i ON i.instrument_id = l.instrument_id
    LIMIT 5
"""):
    P(f"    {r['symbol'] or '?'} → {r['company_id']}")

con.commit()
con.close()

sha_main = subprocess.run(["sha256sum", str(MAIN)], capture_output=True, text=True).stdout.split()[0]
P(f"\n  SHA main: {sha_main}")

(OUT / f"b4_report_{TS}.txt").write_text("\n".join(lines))
P(f"\n✅ B4 COMPLETE")
P(f"  companies: {companies_added} added / {len(companies)} unique")
P(f"  links:     {links_added} added / {len(companies)} companies")
P(f"  documents: {docs_added} added")
P(f"\n  → run again to fetch different page range, or continue to B5")
