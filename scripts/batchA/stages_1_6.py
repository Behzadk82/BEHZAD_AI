#!/usr/bin/env python3
"""BATCH A — Stages 1 + 6 COMPLETE: Data gaps + Macro"""
import sqlite3, sys, os, subprocess, json, time, hashlib, re, gzip
import urllib.request
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batchA")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0"
CODAL_HDRS = {"Referer": "https://search.codal.ir/", "Origin": "https://search.codal.ir"}
CBI_HDRS = {"Referer": "https://www.cbi.ir/"}
CHECKPOINT_CODAL = OUT / "codal_checkpoint.json"
CHECKPOINT_CBI = OUT / "cbi_checkpoint.json"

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


def section_1_diagnose_macro(cur):
    """Diagnose macro tables — do not assume schema"""
    P("\n" + "═"*60)
    P("§1  DIAGNOSE MACRO SCHEMA")
    P("═"*60)
    for tbl in ["macro_series", "macro_observations", "macro_release_calendar", "macro_transmission_analyses"]:
        cols = [c[1] for c in cur.execute(f'PRAGMA table_info("{tbl}")').fetchall()]
        n = cur.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
        notnull = [c[1] for c in cur.execute(f'PRAGMA table_info("{tbl}")').fetchall() if c[3]]
        P(f"\n  {tbl}: {n} rows")
        P(f"    cols: {cols}")
        if notnull: P(f"    NOT NULL: {notnull}")
    return cur.execute("PRAGMA table_info(macro_observations)").fetchall()


def section_2_fetch_cbi():
    """Fetch CBI rates — try multiple URL patterns"""
    P("\n" + "═"*60)
    P("§2  FETCH CBI RATES")
    P("═"*60)
    results = {}

    # 2.1 Main page
    P("\n  main page:")
    resp = get_retry("https://www.cbi.ir/", CBI_HDRS, timeout=20, retries=2, delay=2)
    if resp:
        P(f"    ✓ {len(resp)} bytes")
        # Try to extract USD rate from main page
        # CBI uses various formats - try multiple patterns
        patterns = [
            # format: "دلار 1,234,567"
            (r"دلار[^۰-۹0-9]{0,40}([۰-۹0-9,\.]+)", "dollar_fa"),
            # format: "USD 1234"
            (r"USD[^0-9]{0,20}([0-9,\.]+)", "usd_en"),
            # format: "123,456 ریال" near dollar
            (r"دلار.*?([0-9]{5,7})[^\d]*ریال", "dollar_rial"),
            # json embedded
            (r'"usd[^"]*"\s*:\s*([0-9]+(?:\.[0-9]+)?)', "usd_json"),
        ]
        # (persian digits handled inline)
        for pat, name in patterns:
            m = re.search(pat, resp, re.IGNORECASE | re.DOTALL)
            if m:
                raw_val = m.group(1)
                # convert Persian digits
                persian = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
                val_clean = raw_val.translate(persian).replace(",", "").replace(".", "")
                try:
                    val = float(val_clean) if val_clean else None
                    if val and val > 1000:
                        results["usd_irr"] = val
                        P(f"    ✓ USD/IRR = {val:,} (via {name})")
                        break
                except: pass
        if "usd_irr" not in results:
            P(f"    ✗ USD rate not extracted from main page")
    else:
        P(f"    ✗ CBI unavailable")

    # 2.2 Try specific CBI endpoints for rates
    for url_name, url in [
        ("cbi_rates_page", "https://www.cbi.ir/ExRates/rates_fa.aspx"),
        ("cbi_rates_alt",  "https://www.cbi.ir/ExRates/rates_en.aspx"),
    ]:
        P(f"\n  {url_name}:")
        resp = get_retry(url, CBI_HDRS, timeout=20, retries=2, delay=2)
        if not resp:
            P(f"    ✗ unavailable")
            continue
        P(f"    ✓ {len(resp)} bytes")
        # Find USD rate in page
        persian = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
        # table format likely: code | name | rate
        patterns = [
            r"USD[^<]*</t[dh]>\s*<t[dh][^>]*>([0-9,۰-۹]+)",
            r"دلار آمریکا[^<]*</t[dh]>\s*<t[dh][^>]*>([0-9,۰-۹]+)",
            r'"value"\s*:\s*"?([0-9,\.]+)"?.*?USD',
        ]
        for pat in patterns:
            m = re.search(pat, resp, re.IGNORECASE | re.DOTALL)
            if m:
                raw = m.group(1).translate(persian).replace(",", "")
                try:
                    val = float(raw)
                    if val > 1000:
                        results["usd_irr_cbi"] = val
                        P(f"    ✓ USD/IRR = {val:,}")
                        break
                except: pass
        if "usd_irr_cbi" not in results:
            P(f"    ✗ no USD rate found in {url_name}")

    # 2.3 Try bonbast as backup (failed before but try different endpoint)
    P("\n  bonbast backup:")
    for url in ["https://www.bonbast.com/", "https://bonbast.com/json"]:
        resp = get_retry(url, None, timeout=15, retries=1, delay=2)
        if resp and len(resp) > 500:
            P(f"    ✓ {url} ({len(resp)}c)")
            # try json
            if url.endswith("json"):
                try:
                    j = json.loads(resp)
                    if "usd" in j:
                        results["usd_irr_bonbast"] = float(j["usd"])
                        P(f"    ✓ USD/IRR = {j['usd']:,}")
                except: pass
            else:
                m = re.search(r'data-usd="([0-9]+)"', resp) or re.search(r'USD[^0-9]{0,10}([0-9,]+)', resp)
                if m:
                    val = float(m.group(1).replace(",", ""))
                    if val > 10000:  # bonbast uses rial or toman
                        results["usd_irr_bonbast"] = val
                        P(f"    ✓ USD/IRR = {val:,}")
            break

    P(f"\n  results: {results}")
    return results


def section_3_populate_macro(cur, con, rates):
    """Populate macro_series + macro_observations properly"""
    P("\n" + "═"*60)
    P("§3  POPULATE MACRO TABLES")
    P("═"*60)

    if not rates:
        P("  no rates to populate — skipping")
        return 0

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ts_now = datetime.now(timezone.utc).isoformat()

    # Check macro_series schema
    ms_cols = [c[1] for c in cur.execute('PRAGMA table_info(macro_series)').fetchall()]
    mo_cols = [c[1] for c in cur.execute('PRAGMA table_info(macro_observations)').fetchall()]
    P(f"  macro_series cols: {len(ms_cols)}")
    P(f"  macro_observations cols: {len(mo_cols)} — {mo_cols}")

    # Pick USD rate (prefer CBI over bonbast)
    usd_rate = rates.get("usd_irr_cbi") or rates.get("usd_irr") or rates.get("usd_irr_bonbast")
    if not usd_rate:
        P("  no USD rate available")
        return 0

    # Determine if USD is rial or toman (CBI uses rial, bonbast can be either)
    # CBI official rate is usually rial (~400,000-600,000 in 2024-2026)
    # If value < 100,000 it's probably toman → multiply by 10
    if usd_rate < 100000:
        P(f"  rate {usd_rate} looks like toman — multiplying by 10")
        usd_rate = usd_rate * 10

    P(f"  USD/IRR rate: {usd_rate:,.0f}")

    # Insert series definition
    series_code = "USD_IRR"
    existing_series = cur.execute(
        "SELECT series_id FROM macro_series WHERE indicator_code = ?", (series_code,)
    ).fetchone()

    series_id = None
    if not existing_series:
        # Build row with all NOT NULL columns
        row = {
            "indicator_code": series_code,
            "display_name": "USD/IRR Exchange Rate",
            "category": "exchange_rate",
            "country_code": "IR",
            "frequency": "DAILY",
            "unit": "IRR",
            "currency_code": "USD",
            "seasonal_adjustment": "NONE",
            "source_id": "cbi.ir",
            "source_name": "Central Bank of Iran",
            "source_url": "https://www.cbi.ir/",
            "source_status": "ACTIVE",
            "source_timezone": "Asia/Tehran",
            "created_at": ts_now,
            "updated_at": ts_now,
        }
        # Also try series_id (may be TEXT with auto-generation or PK)
        row["series_id"] = f"MACRO-{series_code}"
        # Only include columns that exist
        row_filtered = {k: v for k, v in row.items() if k in ms_cols}
        cn = ",".join(row_filtered.keys())
        ph = ",".join(["?"] * len(row_filtered))
        try:
            cur.execute(f"INSERT INTO macro_series ({cn}) VALUES ({ph})", list(row_filtered.values()))
            con.commit()
            series_id = row["series_id"]
            P(f"  ✓ macro_series created: {series_code}")
        except Exception as e:
            P(f"  ✗ macro_series insert failed: {e}")
            # fallback: get from existing
            series_id = cur.execute("SELECT series_id FROM macro_series WHERE indicator_code=?", (series_code,)).fetchone()
            if series_id: series_id = series_id[0]
    else:
        series_id = existing_series[0]
        P(f"  macro_series exists: {series_code}")

    if not series_id:
        P("  ✗ no series_id — skipping observations")
        return 0

    # Insert observation into macro_observations
    # Check what columns exist
    P(f"\n  macro_observations columns: {mo_cols}")

    # Try common column patterns
    if "series_id" in mo_cols and "value" in mo_cols and ("period" in mo_cols or "observed_at" in mo_cols or "date" in mo_cols):
        # Determine date column
        date_col = "period" if "period" in mo_cols else "observed_at" if "observed_at" in mo_cols else "date"
        obs_row = {
            "series_id": series_id,
            date_col: today,
            "value": usd_rate,
            "source_id": "cbi.ir",
            "fetched_at": ts_now,
        }
        if "unit" in mo_cols: obs_row["unit"] = "IRR"
        if "quality_status" in mo_cols: obs_row["quality_status"] = "provisional"
        obs_row = {k: v for k, v in obs_row.items() if k in mo_cols}
        cn = ",".join(obs_row.keys())
        ph = ",".join(["?"] * len(obs_row))
        try:
            cur.execute(f"INSERT OR IGNORE INTO macro_observations ({cn}) VALUES ({ph})", list(obs_row.values()))
            con.commit()
            P(f"  ✓ macro_observations: {usd_rate:,.0f} on {today}")
            return 1
        except Exception as e:
            P(f"  ✗ macro_observations insert failed: {e}")
            return 0
    else:
        P(f"  ✗ cannot find insert path — macro_observations columns unexpected")
        P(f"    need: series_id, value, and (period OR observed_at OR date)")
        return 0


def section_4_codal_resume(cur, con):
    """Resume codal from checkpoint"""
    P("\n" + "═"*60)
    P("§4  CODAL RESUME")
    P("═"*60)

    # Load checkpoint
    if CHECKPOINT_CODAL.exists():
        cp = json.loads(CHECKPOINT_CODAL.read_text())
        last_page = cp.get("last_page", 0)
        P(f"  checkpoint: last_page={last_page}")
    else:
        last_page = 0
        P(f"  no checkpoint — starting from page 1")

    # Preload existing hashes
    existing_hashes = set()
    for r in cur.execute("SELECT content_hash FROM company_documents").fetchall():
        if r[0]: existing_hashes.add(r[0])
    P(f"  existing hashes: {len(existing_hashes)}")

    # Symbol maps
    sym_iid = {r["symbol"]: r["instrument_id"] for r in cur.execute("SELECT symbol, instrument_id FROM instruments WHERE symbol IS NOT NULL") if r["symbol"]}
    sym_cid = {}
    for r in cur.execute("SELECT company_id FROM company_identity_registry"):
        cid = r["company_id"] or ""
        if cid.startswith("tse:"): sym_cid[cid[4:]] = cid
    alias_map = {}
    for r in cur.execute("SELECT instrument_id, alias_value FROM instrument_identity_aliases WHERE alias_value IS NOT NULL"):
        if r["alias_value"]: alias_map[r["alias_value"]] = r["instrument_id"]
    P(f"  maps: sym_iid={len(sym_iid)} sym_cid={len(sym_cid)} alias={len(alias_map)}")

    # Target
    target_new = 1500
    inserted = 0
    dup_count = 0
    err_consec = 0
    ok_pages = 0
    pages_done = 0
    start_page = last_page + 1

    P(f"\n  scrape: {start_page} → target +{target_new} new docs")
    P(f"  delay: 3s per page, retry 3x, stop after 5 consecutive errors")

    for page in range(start_page, start_page + 250):
        url = f"https://search.codal.ir/api/search/v2/q?PageNumber={page}&PageSize=20&Category=-1"
        resp = get_retry(url, CODAL_HDRS, timeout=25, retries=3, delay=3)
        if not resp:
            err_consec += 1
            if err_consec >= 5:
                P(f"  page {page}: 5 consecutive errors → stop")
                break
            P(f"  page {page}: ✗ retry ({err_consec}/5)")
            time.sleep(5)
            continue
        err_consec = 0
        try:
            data = json.loads(resp)
            letters = data.get("Letters", [])
        except:
            P(f"  page {page}: parse err")
            continue
        if not letters:
            P(f"  page {page}: empty → stop")
            break
        ok_pages += 1
        pages_done += 1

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
                dup_count += 1
                continue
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
                cn = ",".join(row.keys())
                ph = ",".join(["?"] * len(row))
                cur.execute(f"INSERT OR IGNORE INTO company_documents ({cn}) VALUES ({ph})", list(row.values()))
                if cur.rowcount > 0:
                    page_new += 1
                    inserted += 1
            except: pass

        con.commit()
        if page % 5 == 0 or page_new > 5:
            P(f"  page {page}: +{page_new} (total {inserted}, dup {dup_count})")
        # checkpoint
        cp = {"last_page": page, "inserted_total": inserted, "ts": datetime.now(timezone.utc).isoformat()}
        if page % 10 == 0:
            CHECKPOINT_CODAL.write_text(json.dumps(cp))
        if inserted >= target_new:
            P(f"  reached target {target_new}")
            break
        time.sleep(3)

    cp = {"last_page": page, "inserted_total": inserted, "ts": datetime.now(timezone.utc).isoformat()}
    CHECKPOINT_CODAL.write_text(json.dumps(cp))
    P(f"\n  pages done: {ok_pages}")
    P(f"  inserted: {inserted}")
    P(f"  checkpoint: page {page}, total {inserted}")

    return inserted


def section_5_codal_financials(cur):
    """Detect financial statement documents in codal"""
    P("\n" + "═"*60)
    P("§5  CODAL FINANCIAL STATEMENTS DETECTION")
    P("═"*60)
    # Look for titles matching financial keywords
    kws = ["صورت وضعیت مالی", "صورت سود و زیان", "صورت جریان", "ترازنامه",
           "صورت‌های مالی", "گزارش فعالیت", "اطلاعات مالی"]
    n_total = cur.execute("SELECT COUNT(*) FROM company_documents").fetchone()[0]
    P(f"  total docs: {n_total}")
    n_fin = 0
    for kw in kws:
        rows = cur.execute(
            "SELECT COUNT(*) FROM company_documents WHERE title LIKE ?",
            (f"%{kw}%",)
        ).fetchone()[0]
        if rows > 0:
            P(f"    '{kw}': {rows}")
            n_fin += rows
    P(f"  financial-related: {n_fin} of {n_total}")

    # Try to update document_type for financial docs
    for kw in ["صورت سود و زیان", "صورت وضعیت مالی", "ترازنامه"]:
        cur.execute(
            "UPDATE company_documents SET document_type = 'financial_statement' WHERE title LIKE ? AND document_type != 'financial_statement'",
            (f"%{kw}%",)
        )
    cur.execute("UPDATE company_documents SET document_type = 'monthly_report' WHERE title LIKE '%گزارش ماهانه%' AND document_type NOT IN ('financial_statement','monthly_report')")
    cur.execute("UPDATE company_documents SET document_type = 'agm_notice' WHERE title LIKE '%مجمع%' AND document_type NOT IN ('financial_statement','monthly_report','agm_notice')")
    cur.execute("UPDATE company_documents SET document_type = 'capital_increase' WHERE title LIKE '%افزایش سرمایه%' AND document_type NOT IN ('financial_statement','monthly_report','agm_notice','capital_increase')")
    con = cur.connection
    con.commit()

    P(f"\n  توزیع document_type:")
    for r in cur.execute("SELECT document_type, COUNT(*) FROM company_documents GROUP BY document_type ORDER BY 2 DESC LIMIT 10"):
        P(f"    {r[1]:>6}  {r[0]}")


def section_6_derivatives_test(cur):
    """Test TSETMC derivatives endpoints"""
    P("\n" + "═"*60)
    P("§6  DERIVATIVES BASIC — TSETMC endpoints")
    P("═"*60)
    # Try TSETMC derivative endpoint
    for name, url in [
        ("OptionList",    "http://old.tsetmc.com/tsev2/data/OptionList.aspx"),
        ("FutureList",    "http://old.tsetmc.com/tsev2/data/FutureList.aspx"),
        ("DerivativeInfo", "http://cdn.tsetmc.com/api/Instrument/GetInstrumentSearch/"),
    ]:
        resp = get(url, timeout=15)
        if resp and len(resp) > 50:
            P(f"  {name:<20} ✓ {len(resp)}c :: {resp[:100]}")
        else:
            P(f"  {name:<20} ✗ ({len(resp) if resp else 0}c)")

    # Alternative: query existing instruments for derivative types
    P("\n  از DB — instrument_type:")
    for r in cur.execute("""
        SELECT instrument_type, COUNT(*) FROM instrument_identity_registry
        WHERE instrument_type IN ('مشتقه', 'آتی', 'اختیار', 'ابزار نوین مالی', 'اوراق بدهی')
        GROUP BY instrument_type ORDER BY 2 DESC
    """):
        P(f"    {r[1]:>6}  {r[0]}")


def main():
    t0 = time.time()
    P(f"╔{'═'*58}╗")
    P(f"║  BATCH A — STAGES 1 + 6 COMPLETE  — {TS}  ║")
    P(f"╚{'═'*58}╝")

    my_pid = os.getpid()
    r = subprocess.run(["pgrep", "-af", "stages_1_6"], capture_output=True, text=True)
    for ln in r.stdout.strip().split("\n"):
        if ln and "stages_1_6" in ln and str(my_pid) not in ln.split()[0]:
            P(ln); sys.exit("STOP: another instance")

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # §1 DIAGNOSE
    section_1_diagnose_macro(cur)

    # §2 CBI
    rates = section_2_fetch_cbi()

    # §3 POPULATE MACRO
    macro_obs_added = section_3_populate_macro(cur, con, rates)

    # §4 CODAL RESUME
    codal_added = section_4_codal_resume(cur, con)

    # §5 FINANCIALS
    section_5_codal_financials(cur)

    # §6 DERIVATIVES
    section_6_derivatives_test(cur)

    # FINAL REPORT
    P("\n" + "═"*60)
    P("FINAL SUMMARY")
    P("═"*60)
    P(f"  macro_observations added:  {macro_obs_added}")
    P(f"  codal documents added:     {codal_added}")
    P(f"  codal total:               {cur.execute('SELECT COUNT(*) FROM company_documents').fetchone()[0]}")
    P(f"  macro_series total:        {cur.execute('SELECT COUNT(*) FROM macro_series').fetchone()[0]}")
    P(f"  macro_observations total:  {cur.execute('SELECT COUNT(*) FROM macro_observations').fetchone()[0]}")
    P(f"  elapsed:                   {time.time()-t0:.0f}s")

    P("\n  Codal type distribution:")
    for r in cur.execute("SELECT document_type, COUNT(*) FROM company_documents GROUP BY document_type ORDER BY 2 DESC LIMIT 10"):
        P(f"    {r[1]:>6}  {r[0]}")

    P("\n  Macro series:")
    for r in cur.execute("SELECT indicator_code, display_name, source_id FROM macro_series LIMIT 10"):
        P(f"    {r['indicator_code']:<20} {r['display_name']}  [{r['source_id']}]")

    P("\n  Macro observations (latest):")
    for r in cur.execute("SELECT * FROM macro_observations ORDER BY rowid DESC LIMIT 5"):
        d = dict(r)
        P(f"    {d}")

    con.close()
    P(f"\n✅ BATCH A COMPLETE — Stages 1+6 progress saved to checkpoints")


if __name__ == "__main__":
    main()
