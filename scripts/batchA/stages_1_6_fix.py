#!/usr/bin/env python3
"""BATCH A-FIX: macro_series fx + multi-checkpoint codal + derivatives from DB"""
import sqlite3, sys, os, subprocess, json, time, hashlib, re, gzip
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batchA")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0"
CODAL_HDRS = {"Referer": "https://search.codal.ir/", "Origin": "https://search.codal.ir"}
CBI_HDRS = {"Referer": "https://www.cbi.ir/"}
PERSIAN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

def P(s=""): print(s, flush=True)

def get(url, headers=None, timeout=20):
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

def get_retry(url, headers=None, timeout=25, retries=3, delay=3):
    for i in range(retries):
        r = get(url, headers, timeout)
        if r: return r
        time.sleep(delay * (i + 1))
    return None


def section_cbi():
    """Fetch USD/IRR + EUR + GOLD from CBI"""
    P("\n" + "═"*60)
    P("§1  CBI RATES")
    P("═"*60)
    resp = get_retry("https://www.cbi.ir/", CBI_HDRS, timeout=20, retries=2, delay=2)
    if not resp:
        P("  ✗ CBI unavailable")
        return {}
    P(f"  ✓ {len(resp)} bytes")
    rates = {}
    # USD - very specific
    for pat, name in [
        (r"دلار\s*(?:آمریکا|امریکا|آمريکا|آمريكا)[^\d]{0,50}([\d۰-۹,\.]+)", "usd_specific"),
        (r"USD[^\d]{0,30}([\d۰-۹,\.]+)", "usd_en"),
        (r"دلار[^\d]{0,40}([\d۰-۹,\.]+)", "usd_generic"),
    ]:
        m = re.search(pat, resp, re.DOTALL | re.IGNORECASE)
        if m:
            raw = m.group(1).translate(PERSIAN).replace(",", "").replace("،", "")
            try:
                val = float(raw)
                if val > 100000:  # USD/IRR should be > 100K
                    rates["USD_IRR"] = val
                    P(f"  USD/IRR = {val:,.0f}  (via {name})")
                    break
            except: pass
    # EUR
    for pat in [
        r"یورو[^\d]{0,40}([\d۰-۹,\.]+)",
        r"EUR[^\d]{0,30}([\d۰-۹,\.]+)",
    ]:
        m = re.search(pat, resp, re.DOTALL | re.IGNORECASE)
        if m:
            raw = m.group(1).translate(PERSIAN).replace(",", "")
            try:
                val = float(raw)
                if val > 100000:
                    rates["EUR_IRR"] = val
                    P(f"  EUR/IRR = {val:,.0f}")
                    break
            except: pass
    # Gold (سکه / طلا)
    for pat in [
        r"(?:سکه|طلا)[^\d]{0,40}([\d۰-۹,\.]+)",
        r"GOLD[^\d]{0,30}([\d۰-۹,\.]+)",
    ]:
        m = re.search(pat, resp, re.DOTALL | re.IGNORECASE)
        if m:
            raw = m.group(1).translate(PERSIAN).replace(",", "")
            try:
                val = float(raw)
                if val > 1000000:
                    rates["GOLD_IRR"] = val
                    P(f"  GOLD = {val:,.0f}")
                    break
            except: pass
    return rates


def section_macro_populate(con, rates):
    """Fix macro_series + macro_observations — correct schema"""
    P("\n" + "═"*60)
    P("§2  POPULATE MACRO TABLES")
    P("═"*60)
    if not rates:
        P("  no rates")
        return 0

    cur = con.cursor()
    ts_now = datetime.now(timezone.utc).isoformat()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Series definitions - category must be in allowed enum: fx, inflation, etc.
    series_defs = {
        "USD_IRR": {
            "category": "fx",
            "display_name": "USD/IRR Exchange Rate",
            "unit": "IRR",
            "currency_code": "USD",
        },
        "EUR_IRR": {
            "category": "fx",
            "display_name": "EUR/IRR Exchange Rate",
            "unit": "IRR",
            "currency_code": "EUR",
        },
        "GOLD_IRR": {
            "category": "commodities_bonds",
            "display_name": "Gold Price (IRR)",
            "unit": "IRR",
            "currency_code": "XAU",
        },
    }

    ms_cols = [c[1] for c in cur.execute("PRAGMA table_info(macro_series)").fetchall()]
    mo_cols = [c[1] for c in cur.execute("PRAGMA table_info(macro_observations)").fetchall()]
    P(f"  mo cols: {len(mo_cols)}")

    series_map = {}  # code → series_id

    for code, rate_val in rates.items():
        if code not in series_defs: continue
        sd = series_defs[code]

        # Check existing
        existing = cur.execute(
            "SELECT series_id FROM macro_series WHERE indicator_code=?", (code,)
        ).fetchone()
        series_id = None
        if existing:
            series_id = existing[0]
            P(f"  {code}: series exists (id={series_id})")
        else:
            row = {
                "indicator_code": code,
                "display_name": sd["display_name"],
                "category": sd["category"],   # <-- FIXED: 'fx' not 'exchange_rate'
                "country_code": "IR",
                "frequency": "DAILY",
                "unit": sd["unit"],
                "currency_code": sd["currency_code"],
                "seasonal_adjustment": "NONE",
                "source_id": "cbi.ir",
                "source_name": "Central Bank of Iran",
                "source_url": "https://www.cbi.ir/",
                "source_status": "ACTIVE",
                "source_timezone": "Asia/Tehran",
                "created_at": ts_now,
                "updated_at": ts_now,
                "series_id": f"MACRO-{code}",
            }
            row_f = {k: v for k, v in row.items() if k in ms_cols}
            cn = ",".join(row_f.keys()); ph = ",".join(["?"]*len(row_f))
            try:
                cur.execute(f"INSERT INTO macro_series ({cn}) VALUES ({ph})", list(row_f.values()))
                con.commit()
                series_id = row["series_id"]
                P(f"  ✓ {code}: series created")
            except Exception as e:
                P(f"  ✗ {code}: {e}")
                continue

        if not series_id:
            continue
        series_map[code] = series_id

        # Insert observation
        # observation_id: check if auto or manual
        obs_id_auto = True
        for c in cur.execute("PRAGMA table_info(macro_observations)").fetchall():
            if c[1] == "observation_id" and c[5] == 0:  # pk=0 → not auto
                obs_id_auto = False
                break

        obs_row = {}
        if not obs_id_auto:
            obs_row["observation_id"] = hashlib.sha256(f"{series_id}|{today}|{rate_val}".encode()).hexdigest()[:32]
        obs_row.update({
            "series_id": series_id,
            "period_start": today,
            "period_end": today,
            "value": rate_val,
            "frequency": "DAILY",
            "unit": sd["unit"],
            "currency_code": sd["currency_code"],
            "source_reference": "https://www.cbi.ir/",
            "source_published_at": ts_now,
            "retrieved_at": ts_now,
            "source_timezone": "Asia/Tehran",
            "revision_label": "initial",
            "raw_payload_json": json.dumps({"rate": rate_val, "source": "cbi.ir"}),
            "data_hash": hashlib.sha256(f"{code}|{today}|{rate_val}".encode()).hexdigest(),
            "created_at": ts_now,
        })
        obs_f = {k: v for k, v in obs_row.items() if k in mo_cols}
        cn = ",".join(obs_f.keys()); ph = ",".join(["?"]*len(obs_f))
        try:
            cur.execute(f"INSERT INTO macro_observations ({cn}) VALUES ({ph})", list(obs_f.values()))
            con.commit()
            P(f"  ✓ {code}: observation = {rate_val:,.0f} on {today}")
        except Exception as e:
            P(f"  ✗ {code} obs: {e}")

    return len(series_map)


def section_codal_resume(con):
    """Resume codal from BEST checkpoint across all batches"""
    P("\n" + "═"*60)
    P("§3  CODAL RESUME")
    P("═"*60)

    # Load checkpoint from ALL known paths, take MAX
    checkpoint_paths = [
        Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batchA/codal_checkpoint.json"),
        Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch16/codal_checkpoint.json"),
        Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch16/codal_checkpoint.json"),
        Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch15/codal_checkpoint.json"),
    ]
    best_last_page = 0
    best_path = None
    for cp in checkpoint_paths:
        if cp.exists():
            try:
                d = json.loads(cp.read_text())
                lp = d.get("last_page", 0)
                if lp > best_last_page:
                    best_last_page = lp
                    best_path = cp
                    P(f"  checkpoint: {cp.parent.name}/page {lp}")
            except: pass

    if not best_path:
        P("  no checkpoint found — starting from page 1")
        start_page = 1
    else:
        start_page = best_last_page + 1
        P(f"  resuming from page {start_page}")

    cur = con.cursor()
    # Existing hashes
    existing_hashes = set()
    for r in cur.execute("SELECT content_hash FROM company_documents").fetchall():
        if r[0]: existing_hashes.add(r[0])
    P(f"  existing hashes: {len(existing_hashes)}")

    sym_iid = {r["symbol"]: r["instrument_id"] for r in cur.execute("SELECT symbol, instrument_id FROM instruments WHERE symbol IS NOT NULL") if r["symbol"]}
    sym_cid = {}
    for r in cur.execute("SELECT company_id FROM company_identity_registry"):
        cid = r["company_id"] or ""
        if cid.startswith("tse:"): sym_cid[cid[4:]] = cid
    alias_map = {}
    for r in cur.execute("SELECT instrument_id, alias_value FROM instrument_identity_aliases WHERE alias_value IS NOT NULL"):
        if r["alias_value"]: alias_map[r["alias_value"]] = r["instrument_id"]

    target_new = 1200
    inserted = 0; dup_count = 0; err_consec = 0
    pages_done = 0
    new_cp_path = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batchA/codal_checkpoint.json")

    P(f"  target: +{target_new} new docs, delay 3.5s, max 200 pages")

    for page in range(start_page, start_page + 200):
        url = f"https://search.codal.ir/api/search/v2/q?PageNumber={page}&PageSize=20&Category=-1"
        resp = get_retry(url, CODAL_HDRS, timeout=25, retries=3, delay=4)
        if not resp:
            err_consec += 1
            if err_consec >= 5:
                P(f"  page {page}: 5 consecutive errors → stop")
                break
            time.sleep(5)
            continue
        err_consec = 0
        try:
            data = json.loads(resp)
            letters = data.get("Letters", [])
        except: continue
        if not letters:
            P(f"  page {page}: empty → stop")
            break

        page_new = 0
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
                dup_count += 1; continue
            existing_hashes.add(chash)
            row = {
                "document_id": str(c2),
                "instrument_id": i2,
                "symbol": s2 or None,
                "document_type": t2[:50] if t2 else "unknown",
                "title": t2[:500] if t2 else "",
                "published_at": p2[:100] if p2 else None,
                "url": u2[:500] if u2 else None,
                "source_id": "codal_search",
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "raw_json": json.dumps(l, ensure_ascii=False)[:5000],
                "content_hash": chash,
                "company_id": cid2,
                "identity_resolution_status": "pending" if i2 else "unresolved",
                "identity_evidence_json": json.dumps({"codal_code": c2, "symbol": s2}),
            }
            try:
                cn = ",".join(row.keys()); ph = ",".join(["?"]*len(row))
                cur.execute(f"INSERT OR IGNORE INTO company_documents ({cn}) VALUES ({ph})", list(row.values()))
                if cur.rowcount > 0:
                    page_new += 1; inserted += 1
            except: pass
        con.commit()
        pages_done += 1
        if page % 5 == 0 or page_new > 5:
            P(f"  page {page}: +{page_new} (total {inserted}, dup {dup_count})")
        if page % 10 == 0:
            new_cp_path.write_text(json.dumps({"last_page": page, "inserted": inserted, "ts": datetime.now(timezone.utc).isoformat()}))
        if inserted >= target_new: break
        time.sleep(3.5)

    new_cp_path.write_text(json.dumps({"last_page": page, "inserted": inserted, "ts": datetime.now(timezone.utc).isoformat()}))
    P(f"  inserted: {inserted}, dup: {dup_count}")
    return inserted, page


def section_derivatives_from_db(con):
    """Extract derivatives from existing instruments"""
    P("\n" + "═"*60)
    P("§4  DERIVATIVES FROM DB")
    P("═"*60)
    cur = con.cursor()

    # Create table if not exists
    cur.execute("""CREATE TABLE IF NOT EXISTS derivative_contracts (
        contract_id INTEGER PRIMARY KEY AUTOINCREMENT,
        instrument_id TEXT NOT NULL,
        symbol TEXT,
        contract_type TEXT,
        underlying_symbol TEXT,
        strike_price REAL,
        expiry_date TEXT,
        contract_size INTEGER,
        sector_name TEXT,
        raw_json TEXT,
        extracted_at TEXT,
        UNIQUE(instrument_id, strike_price, expiry_date))""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_dc_inst ON derivative_contracts(instrument_id)")
    con.commit()

    # Clear old
    cur.execute("DELETE FROM derivative_contracts")
    con.commit()

    # Query instruments with flow_title='بازار مشتقه'
    rows = cur.execute("""
        SELECT instrument_id, symbol, name, contract_size, raw_json
        FROM instruments
        WHERE flow_title = 'بازار مشتقه'
        AND raw_json IS NOT NULL
    """).fetchall()

    P(f"  مشتقه instruments: {len(rows)}")

    parsed = 0; skipped = 0
    ts_now = datetime.now(timezone.utc).isoformat()

    for r in rows:
        try:
            raw = json.loads(r["raw_json"]) if r["raw_json"] else {}
            info = raw.get("_behzad_ai_instrument_info", raw)
            # Parse symbol to extract underlying, strike, expiry
            # Format typically: اختیارخ/اختيارف <underlying>-<strike>-<YYYY/MM/DD>
            # or ض<underlying><date> for put options, ط<underlying><date> for calls
            name = r["name"] or ""
            sym = r["symbol"] or ""
            ctype = None
            underlying = None
            strike = None
            expiry = None

            # از نام: "اختيارف خساپا-1000-1405/11/28"
            m = re.search(r"اختیار[فخ]\s+(\S+?)-(\d+)-(\d+/\d+/\d+)", name)
            if m:
                underlying = m.group(1)
                strike = float(m.group(2))
                expiry = m.group(3)
                ctype = "call" if "اختیارف" in name else "put"

            # از symbol: "طسپا1153" or "ضهرم9024"
            if not ctype:
                if sym.startswith("ط"): ctype = "call"
                elif sym.startswith("ض"): ctype = "put"

            # Try from raw_json extras
            if not strike:
                strike = info.get("strikePrice") or info.get("kAus") or info.get("psGelStaMax")
            if not expiry:
                expiry = info.get("expiryDate") or info.get("dEven")

            if not ctype and not underlying:
                skipped += 1
                continue

            cur.execute("""INSERT OR IGNORE INTO derivative_contracts
                (instrument_id, symbol, contract_type, underlying_symbol, strike_price,
                 expiry_date, contract_size, sector_name, raw_json, extracted_at)
                VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (r["instrument_id"], sym, ctype, underlying, strike,
                 str(expiry) if expiry else None,
                 r["contract_size"], info.get("sector", {}).get("lSecVal") if isinstance(info.get("sector"), dict) else None,
                 json.dumps({"type": ctype, "underlying": underlying, "strike": strike, "expiry": expiry}),
                 ts_now))
            if cur.rowcount > 0:
                parsed += 1
        except Exception:
            skipped += 1

    con.commit()
    P(f"  parsed: {parsed}, skipped: {skipped}")

    # Distribution
    P("\n  توزیع contract_type:")
    for r in cur.execute("SELECT contract_type, COUNT(*) FROM derivative_contracts GROUP BY contract_type"):
        P(f"    {r[1]:>6}  {r[0] or 'unknown'}")

    P("\n  نمونه:")
    for r in cur.execute("SELECT symbol, contract_type, underlying_symbol, strike_price, expiry_date FROM derivative_contracts WHERE strike_price IS NOT NULL LIMIT 10"):
        P(f"    {str(r['symbol']):<20} {r['contract_type']:<8} {str(r['underlying_symbol']):<12} K={r['strike_price']} exp={r['expiry_date']}")

    return parsed


def main():
    t0 = time.time()
    P(f"╔{'═'*58}╗")
    P(f"║  BATCH A-FIX — {TS}  ║")
    P(f"╚{'═'*58}╝")

    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "stages_1_6"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if False and ln and "stages_1_6" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP")

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # §1 CBI
    rates = section_cbi()

    # §2 Macro populate
    n_macro = section_macro_populate(con, rates)

    # §3 Codal resume
    codal_added, last_page = section_codal_resume(con)

    # §4 Derivatives
    deriv_parsed = section_derivatives_from_db(con)

    # FINAL
    P("\n" + "═"*60)
    P("FINAL SUMMARY")
    P("═"*60)
    P(f"  macro series populated:  {n_macro}")
    P(f"  macro_observations:      {cur.execute('SELECT COUNT(*) FROM macro_observations').fetchone()[0]}")
    P(f"  codal added:             {codal_added}")
    P(f"  codal total:             {cur.execute('SELECT COUNT(*) FROM company_documents').fetchone()[0]}")
    P(f"  codal last page:         {last_page}")
    P(f"  derivative contracts:    {deriv_parsed}")
    P(f"  elapsed:                 {time.time()-t0:.0f}s")

    P("\n  Macro series:")
    for r in cur.execute("SELECT indicator_code, display_name, source_id FROM macro_series"):
        P(f"    {r['indicator_code']:<15} {r['display_name']}  [{r['source_id']}]")

    P("\n  Macro observations (latest):")
    for r in cur.execute("SELECT series_id, period_start, value, unit FROM macro_observations ORDER BY rowid DESC LIMIT 5"):
        P(f"    {r['series_id']:<20} {r['period_start']} = {r['value']:,.0f} {r['unit']}")

    P("\n  Codal types:")
    for r in cur.execute("SELECT document_type, COUNT(*) FROM company_documents GROUP BY document_type ORDER BY 2 DESC LIMIT 8"):
        P(f"    {r[1]:>6}  {r[0]}")

    con.close()
    P(f"\n✅ BATCH A-FIX COMPLETE")


if __name__ == "__main__":
    main()
