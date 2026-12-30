#!/usr/bin/env python3
"""Fix macro_series source_status + populate macro_observations"""
import sqlite3, sys, os, subprocess, json, time, hashlib, re, gzip
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"
CBI_HDRS = {"Referer": "https://www.cbi.ir/"}
PERSIAN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

def P(s=""): print(s, flush=True)

def get(url, headers=None, timeout=20):
    try:
        h = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate"}
        if headers: h.update(headers)
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except: return None


def main():
    P(f"═══ MACRO ONLY — {datetime.now().strftime('%Y%m%d_%H%M%S')} ═══")
    
    # 1. Fetch CBI
    resp = get("https://www.cbi.ir/", CBI_HDRS, timeout=20)
    if not resp: sys.exit("CBI unavailable")
    P(f"  CBI: {len(resp)} bytes")
    
    rates = {}
    for name, pats in [
        ("USD_IRR", [r"دلار\s*(?:آمریکا|امریکا|آمريکا|آمريكا)[^\d]{0,50}([\d۰-۹,\.]+)",
                     r"USD[^\d]{0,30}([\d۰-۹,\.]+)",
                     r"دلار[^\d]{0,40}([\d۰-۹,\.]+)"]),
        ("EUR_IRR", [r"یورو[^\d]{0,40}([\d۰-۹,\.]+)",
                     r"EUR[^\d]{0,30}([\d۰-۹,\.]+)"]),
    ]:
        for pat in pats:
            m = re.search(pat, resp, re.DOTALL | re.IGNORECASE)
            if m:
                raw = m.group(1).translate(PERSIAN).replace(",", "")
                try:
                    val = float(raw)
                    if val > 100000:
                        rates[name] = val
                        P(f"  {name} = {val:,.0f}")
                        break
                except: pass
    
    if not rates: sys.exit("no rates extracted")
    
    con = sqlite3.connect(DB, timeout=60)
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    
    ts_now = datetime.now(timezone.utc).isoformat()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    
    ms_cols = [c[1] for c in cur.execute("PRAGMA table_info(macro_series)").fetchall()]
    mo_cols = [c[1] for c in cur.execute("PRAGMA table_info(macro_observations)").fetchall()]
    
    series_defs = {
        "USD_IRR": {
            "category": "fx", "display_name": "USD/IRR Exchange Rate",
            "frequency": "daily", "unit": "IRR", "currency_code": "USD",
            "source_status": "connected",  # <-- FIX: valid enum
        },
        "EUR_IRR": {
            "category": "fx", "display_name": "EUR/IRR Exchange Rate",
            "frequency": "daily", "unit": "IRR", "currency_code": "EUR",
            "source_status": "connected",
        },
    }
    
    n_series = 0; n_obs = 0
    
    for code, rate_val in rates.items():
        if code not in series_defs: continue
        sd = series_defs[code]
        
        existing = cur.execute("SELECT series_id FROM macro_series WHERE indicator_code=?", (code,)).fetchone()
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
                "source_status": sd["source_status"],  # 'connected'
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
                n_series += 1
                P(f"  ✓ {code}: series created (id={series_id})")
            except Exception as e:
                P(f"  ✗ {code}: {e}")
                continue
        
        # observation_id auto?
        obs_id_auto = True
        for c in cur.execute("PRAGMA table_info(macro_observations)").fetchall():
            if c[1] == "observation_id" and c[5] == 0:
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
            "frequency": "daily",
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
            n_obs += 1
            P(f"  ✓ {code}: obs = {rate_val:,.0f} on {today}")
        except Exception as e:
            P(f"  ✗ {code} obs: {e}")
    
    P(f"\n═══ FINAL ═══")
    P(f"  macro_series added:  {n_series}")
    P(f"  macro_obs added:     {n_obs}")
    P(f"  macro_series total:  {cur.execute('SELECT COUNT(*) FROM macro_series').fetchone()[0]}")
    P(f"  macro_obs total:     {cur.execute('SELECT COUNT(*) FROM macro_observations').fetchone()[0]}")
    
    P("\n  Macro series:")
    for r in cur.execute("SELECT indicator_code, display_name, source_status, source_id FROM macro_series"):
        P(f"    {r['indicator_code']:<15} {r['display_name']:<30} [{r['source_status']}] {r['source_id']}")
    
    P("\n  Macro observations:")
    for r in cur.execute("SELECT series_id, period_start, value, unit FROM macro_observations ORDER BY rowid DESC LIMIT 10"):
        P(f"    {str(r['series_id']):<22} {r['period_start']} = {r['value']:,.0f} {r['unit']}")
    
    con.close()
    P("\n✅ MACRO COMPLETE — BATCH A DONE")

if __name__ == "__main__":
    main()
