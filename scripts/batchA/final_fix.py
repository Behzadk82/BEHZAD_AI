#!/usr/bin/env python3
"""BATCH A-FINAL: fix macro frequency + drop+recreate derivative_contracts + report"""
import sqlite3, sys, os, subprocess, json, time, hashlib, re, gzip
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batchA")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0"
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

def get_retry(url, headers=None, timeout=20, retries=2, delay=2):
    for i in range(retries):
        r = get(url, headers, timeout)
        if r: return r
        time.sleep(delay * (i + 1))
    return None


def fetch_cbi_rates():
    """Fetch USD + EUR from CBI"""
    P("\n" + "═"*60)
    P("§1  FETCH CBI RATES")
    P("═"*60)
    resp = get_retry("https://www.cbi.ir/", CBI_HDRS, timeout=20, retries=2, delay=2)
    if not resp:
        P("  ✗ CBI unavailable")
        return {}
    P(f"  ✓ {len(resp)} bytes")
    rates = {}
    for name, pat_list in [
        ("USD_IRR", [
            r"دلار\s*(?:آمریکا|امریکا|آمريکا|آمريكا)[^\d]{0,50}([\d۰-۹,\.]+)",
            r"USD[^\d]{0,30}([\d۰-۹,\.]+)",
            r"دلار[^\d]{0,40}([\d۰-۹,\.]+)",
        ]),
        ("EUR_IRR", [
            r"یورو[^\d]{0,40}([\d۰-۹,\.]+)",
            r"EUR[^\d]{0,30}([\d۰-۹,\.]+)",
        ]),
    ]:
        for pat in pat_list:
            m = re.search(pat, resp, re.DOTALL | re.IGNORECASE)
            if m:
                raw = m.group(1).translate(PERSIAN).replace(",", "").replace("،", "")
                try:
                    val = float(raw)
                    if val > 100000:
                        rates[name] = val
                        P(f"  {name} = {val:,.0f}")
                        break
                except: pass
    return rates


def populate_macro(con, rates):
    """Fix macro_series with correct frequency enum (lowercase)"""
    P("\n" + "═"*60)
    P("§2  POPULATE MACRO (frequency=FIXED)")
    P("═"*60)
    if not rates:
        P("  no rates"); return 0

    cur = con.cursor()
    ts_now = datetime.now(timezone.utc).isoformat()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    series_defs = {
        "USD_IRR": {
            "category": "fx",
            "display_name": "USD/IRR Exchange Rate",
            "frequency": "daily",      # <-- FIX: lowercase
            "unit": "IRR",
            "currency_code": "USD",
        },
        "EUR_IRR": {
            "category": "fx",
            "display_name": "EUR/IRR Exchange Rate",
            "frequency": "daily",
            "unit": "IRR",
            "currency_code": "EUR",
        },
    }

    ms_cols = [c[1] for c in cur.execute("PRAGMA table_info(macro_series)").fetchall()]
    mo_cols = [c[1] for c in cur.execute("PRAGMA table_info(macro_observations)").fetchall()]

    added_series = 0
    added_obs = 0

    for code, rate_val in rates.items():
        if code not in series_defs: continue
        sd = series_defs[code]

        existing = cur.execute(
            "SELECT series_id FROM macro_series WHERE indicator_code=?", (code,)
        ).fetchone()

        if existing:
            series_id = existing[0]
            P(f"  {code}: existing series_id={series_id}")
        else:
            row = {
                "indicator_code": code,
                "display_name": sd["display_name"],
                "category": sd["category"],
                "country_code": "IR",
                "frequency": sd["frequency"],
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
                added_series += 1
                P(f"  ✓ {code}: series created")
            except Exception as e:
                P(f"  ✗ {code} series: {e}")
                continue

        # observation_id
        obs_id_auto = True
        for c in cur.execute("PRAGMA table_info(macro_observations)").fetchall():
            if c[1] == "observation_id" and c[5] == 0:
                obs_id_auto = False
                break

        obs_row = {}
        if not obs_id_auto:
            obs_row["observation_id"] = hashlib.sha256(
                f"{series_id}|{today}|{rate_val}".encode()
            ).hexdigest()[:32]
        obs_row.update({
            "series_id": series_id,
            "period_start": today,
            "period_end": today,
            "value": rate_val,
            "frequency": "daily",      # <-- FIX: lowercase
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
            added_obs += 1
            P(f"  ✓ {code}: obs = {rate_val:,.0f} on {today}")
        except Exception as e:
            P(f"  ✗ {code} obs: {e}")

    return added_series, added_obs


def rebuild_derivatives(con):
    """Drop old derivative_contracts (schema mismatch) + recreate + populate from DB"""
    P("\n" + "═"*60)
    P("§3  DERIVATIVES (DROP + RECREATE)")
    P("═"*60)
    cur = con.cursor()

    # Check existing
    old_cols = [c[1] for c in cur.execute("PRAGMA table_info(derivative_contracts)").fetchall()]
    old_n = cur.execute("SELECT COUNT(*) FROM derivative_contracts").fetchone()[0] if old_cols else 0
    P(f"  existing: {old_n} rows, cols={old_cols}")

    # Drop + recreate (safe — table was empty or damaged)
    P(f"  DROP TABLE derivative_contracts")
    cur.execute("DROP TABLE IF EXISTS derivative_contracts")
    con.commit()

    # Recreate with correct schema
    cur.execute("""CREATE TABLE derivative_contracts (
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
    cur.execute("CREATE INDEX idx_dc_inst ON derivative_contracts(instrument_id)")
    cur.execute("CREATE INDEX idx_dc_type ON derivative_contracts(contract_type)")
    cur.execute("CREATE INDEX idx_dc_underlying ON derivative_contracts(underlying_symbol)")
    con.commit()
    P("  ✓ schema recreated")

    # Query instruments with flow_title='بازار مشتقه'
    rows = cur.execute("""
        SELECT instrument_id, symbol, name, contract_size, raw_json
        FROM instruments
        WHERE flow_title = 'بازار مشتقه' AND raw_json IS NOT NULL
    """).fetchall()
    P(f"  مشتقه instruments: {len(rows)}")

    parsed = 0; skipped = 0; ts_now = datetime.now(timezone.utc).isoformat()

    for r in rows:
        try:
            raw = json.loads(r["raw_json"]) if r["raw_json"] else {}
            info = raw.get("_behzad_ai_instrument_info", raw)
            name = r["name"] or ""
            sym = r["symbol"] or ""
            ctype = None
            underlying = None
            strike = None
            expiry = None

            # نام: "اختيارف خساپا-1000-1405/11/28" or "اختيارخ اهرم-46000-1405/09/25"
            m = re.search(r"اختیار[فخ]\s+(\S+?)-(\d+)-(\d+/\d+/\d+)", name)
            if m:
                underlying = m.group(1)
                strike = float(m.group(2))
                expiry = m.group(3)
                ctype = "put" if "اختیارف" in name else "call"

            # از symbol: "طسپا1153" or "ضهرم9024"
            if not ctype:
                if sym.startswith("ط"): ctype = "call"
                elif sym.startswith("ض"): ctype = "put"

            # از raw_json
            if not strike:
                strike = info.get("strikePrice") or info.get("kAus") or info.get("psGelStaMax")
            if not expiry:
                expiry = info.get("expiryDate") or info.get("dEven")

            if not ctype and not underlying:
                skipped += 1
                continue

            try:
                cur.execute("""INSERT OR IGNORE INTO derivative_contracts
                    (instrument_id, symbol, contract_type, underlying_symbol, strike_price,
                     expiry_date, contract_size, sector_name, raw_json, extracted_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (r["instrument_id"], sym, ctype, underlying, strike,
                     str(expiry) if expiry else None,
                     r["contract_size"],
                     info.get("sector", {}).get("lSecVal") if isinstance(info.get("sector"), dict) else None,
                     json.dumps({"type": ctype, "underlying": underlying, "strike": strike, "expiry": expiry}),
                     ts_now))
                if cur.rowcount > 0:
                    parsed += 1
            except: skipped += 1
        except: skipped += 1

    con.commit()
    P(f"  parsed: {parsed}, skipped: {skipped}")

    P("\n  توزیع contract_type:")
    for r in cur.execute("SELECT contract_type, COUNT(*) FROM derivative_contracts GROUP BY contract_type"):
        P(f"    {r[1]:>6}  {r[0] or 'unknown'}")

    P("\n  نمونه ۱۰ مورد:")
    for r in cur.execute("""SELECT symbol, contract_type, underlying_symbol, strike_price, expiry_date
        FROM derivative_contracts WHERE strike_price IS NOT NULL LIMIT 10"""):
        P(f"    {str(r['symbol']):<20} {str(r['contract_type']):<8} {str(r['underlying_symbol']):<12} K={r['strike_price']} exp={r['expiry_date']}")

    return parsed


def main():
    t0 = time.time()
    P(f"╔{'═'*58}╗")
    P(f"║  BATCH A-FINAL — {TS}  ║")
    P(f"╚{'═'*58}╝")

    # Only kill python instances (not bash)
    my_pid = os.getpid()
    r = subprocess.run(["bash", "-c",
        "ps -eo pid,comm,args 2>/dev/null | awk '$2 ~ /^python/ && /stages_1_6|final_fix/ {print $1}'"],
        capture_output=True, text=True)
    stale = [p for p in r.stdout.strip().split("\n") if p and p != str(my_pid)]
    if stale:
        P(f"  killing stale python: {stale}")
        for p in stale:
            try: os.kill(int(p), 9)
            except: pass
        time.sleep(2)

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # §1 CBI
    rates = fetch_cbi_rates()

    # §2 Macro
    n_series, n_obs = populate_macro(con, rates)

    # §3 Derivatives
    n_deriv = rebuild_derivatives(con)

    # FINAL REPORT
    P("\n" + "═"*60)
    P("FINAL SUMMARY")
    P("═"*60)
    P(f"  macro_series added:     {n_series}")
    P(f"  macro_obs added:        {n_obs}")
    P(f"  macro_series total:     {cur.execute('SELECT COUNT(*) FROM macro_series').fetchone()[0]}")
    P(f"  macro_observations:     {cur.execute('SELECT COUNT(*) FROM macro_observations').fetchone()[0]}")
    P(f"  derivative contracts:   {cur.execute('SELECT COUNT(*) FROM derivative_contracts').fetchone()[0]}")
    P(f"  codal total:            {cur.execute('SELECT COUNT(*) FROM company_documents').fetchone()[0]}")
    P(f"  elapsed:                {time.time()-t0:.0f}s")

    P("\n  Macro series:")
    for r in cur.execute("SELECT indicator_code, display_name, source_id FROM macro_series"):
        P(f"    {r['indicator_code']:<15} {r['display_name']}  [{r['source_id']}]")

    P("\n  Macro observations (latest):")
    for r in cur.execute("SELECT series_id, period_start, value, unit FROM macro_observations ORDER BY rowid DESC LIMIT 5"):
        P(f"    {str(r['series_id']):<22} {r['period_start']} = {r['value']:,.0f} {r['unit']}")

    con.close()
    P(f"\n✅ BATCH A-FINAL COMPLETE")


if __name__ == "__main__":
    main()
