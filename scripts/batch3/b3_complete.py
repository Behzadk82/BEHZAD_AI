#!/usr/bin/env python3
"""
BATCH 3 — Direct scrape: TSETMC backfill + Codal/Rahavard probe
No API keys. Full time range. Real-time insert. No bloat. Rolling backup. Checkpoint.
"""
import sqlite3, json, sys, subprocess, shutil, urllib.request, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch3")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP_DIR = Path(f"/storage/emulated/0/BEHZAD_AI_DB_BACKUP_B3_{TS}")
BACKUP_DB = BACKUP_DIR / "pre.db"
CHECKPOINT = OUT / "checkpoint.json"

WORKERS = 5
TIMEOUT = 30
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"
PERSIAN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
BATCH_SIZE = 50  # 50 stocks per run

lines = []
def P(s=""):
    print(s, flush=True); lines.append(s)

def to_en(s):
    return (s or "").translate(PERSIAN)

def http_get(url, timeout=TIMEOUT):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="replace")
    except Exception:
        return None

P(f"═══ B3 — {TS} ═══")

# checkpoint load
if CHECKPOINT.exists():
    cp = json.loads(CHECKPOINT.read_text())
    P(f"  resume: {len(cp.get('done_ids',[]))} done")
else:
    cp = {"done_ids": [], "failed_ids": []}

# ۰. Process check
P("\n【۰】 Process check")
r = subprocess.run(["bash","-c","ps aux 2>/dev/null | grep -E 'behzad_ai|sqlite3' | grep -v grep | grep -v b3_complete"], capture_output=True, text=True)
if r.stdout.strip(): P(r.stdout); sys.exit("STOP")
P("  ✓")

# ۱. Backup
P("\n【۱】 Backup")
free = shutil.disk_usage(MAIN).free
P(f"  free: {free/(1024**3):.1f} GiB")
if free < 7*(1024**3): sys.exit("STOP: free < 7 GiB")
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
src = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=120)
dst = sqlite3.connect(str(BACKUP_DB))
src.backup(dst); dst.close(); src.close()
sha_bk = subprocess.run(["sha256sum",str(BACKUP_DB)],capture_output=True,text=True).stdout.split()[0]
(BACKUP_DIR/"sha256.txt").write_text(f"{sha_bk}  pre.db\n")
P(f"  {BACKUP_DB}")
con = sqlite3.connect(str(BACKUP_DB))
ic = con.execute("PRAGMA integrity_check").fetchone()[0]; con.close()
if ic != "ok": sys.exit(f"STOP: backup integrity={ic}")
P(f"  integrity: {ic}")

# ۲. Connectivity
P("\n【۲】 Connectivity")
for name, url in [
    ("tsetmc_old","http://old.tsetmc.com/"),
    ("tsetmc_cdn","http://cdn.tsetmc.com/"),
    ("codal_search","https://search.codal.ir/"),
    ("rahavard365","https://www.rahavard365.com/"),
]:
    t0 = time.time()
    txt = http_get(url, 15)
    dt = time.time() - t0
    ok = txt is not None and len(txt) > 100
    P(f"  {name:<15} {'✓' if ok else '✗'} ({dt:.2f}s, {len(txt) if txt else 0})")

# ۳. TSETMC test
P("\n【۳】 TSETMC history endpoint")
TEST_INS = "46348559193224090"  # خودرو
tsetmc_endpoint = None
for url in [
    f"http://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx?i={TEST_INS}&Top=100&A=0",
    f"http://cdn.tsetmc.com/api/Instrument/GetInstrumentHistory/{TEST_INS}/0/true/false",
]:
    txt = http_get(url, 15)
    if txt and len(txt) > 50:
        P(f"  ✓ {url[:75]}... ({len(txt)} bytes)")
        P(f"  sample: {txt[:200]}")
        tsetmc_endpoint = url; break
if not tsetmc_endpoint:
    P("  ✗ TSETMC endpoints failed")

# ۴. Low-coverage stocks
P("\n【۴】 Low-coverage stocks")
con = sqlite3.connect(str(MAIN), timeout=60)
con.execute("PRAGMA journal_mode=WAL")
con.row_factory = sqlite3.Row
cur = con.cursor()

q = """
    SELECT i.instrument_id, i.symbol,
           COALESCE(SUM(CASE WHEN h.volume>0 THEN 1 ELSE 0 END),0) as traded
    FROM instruments i
    INNER JOIN instrument_identity_registry r ON i.instrument_id = r.instrument_id
    LEFT JOIN market_history_records h ON i.instrument_id = h.instrument_id
    WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
      AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
    GROUP BY i.instrument_id
    HAVING traded < 100
    ORDER BY traded ASC
"""
low = cur.execute(q).fetchall()
P(f"  count: {len(low)}")

# ۵. TSETMC backfill
if tsetmc_endpoint and low:
    P(f"\n【۵】 TSETMC backfill ({BATCH_SIZE} stocks this run)")

    # create batch (safe insert)
    batch_id = None
    try:
        cur.execute("INSERT INTO market_data_batches (source_id) VALUES (?)", ("tsetmc_old_scraper",))
        batch_id = cur.lastrowid
        con.commit()
        P(f"  batch_id: {batch_id}")
    except Exception as e:
        P(f"  ⚠ batch: {e}")

    def parse_history(txt):
        result = []
        for line in (txt or "").strip().split(";"):
            line = line.strip()
            if not line: continue
            parts = line.split(",")
            if len(parts) < 9: continue
            try:
                date_raw = to_en(parts[0])
                if len(date_raw) != 8 or not date_raw.isdigit(): continue
                result.append({
                    "date": date_raw,
                    "open": float(to_en(parts[1]) or 0),
                    "high": float(to_en(parts[2]) or 0),
                    "low": float(to_en(parts[3]) or 0),
                    "close": float(to_en(parts[4]) or 0),
                    "prev": float(to_en(parts[5]) or 0),
                    "volume": float(to_en(parts[6]) or 0),
                    "value": float(to_en(parts[7]) or 0),
                    "trades": float(to_en(parts[8]) or 0),
                })
            except: continue
        return result

    def fetch(ins):
        url = f"http://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx?i={ins}&Top=999999999&A=0"
        return parse_history(http_get(url, 30))

    def insert_rows(ins, sym, rows, bid):
        ins_n = 0; sk_n = 0
        for r in rows:
            srid = f"{ins}:{r['date']}"
            try:
                cur.execute("""
                    INSERT OR IGNORE INTO market_history_records
                    (instrument_id,symbol,source_id,source_record_id,source_date_raw,
                     open_price,high_price,low_price,close_price,previous_close,
                     volume,value,trade_count,price_unit,volume_unit,currency,
                     adjustment_status,quality_status,batch_id,fetched_at,last_price)
                    VALUES (?,?,?,?,?, ?,?,?,?,?, ?,?,?,?,?,?, ?,?,?,CURRENT_TIMESTAMP,?)
                """, (ins, sym, "tsetmc_old_scraper", srid, r["date"],
                      r["open"],r["high"],r["low"],r["close"],r["prev"],
                      r["volume"],r["value"],r["trades"],
                      "IRR","share","IRR","unknown",
                      "complete" if r["volume"]>0 else "incomplete",
                      bid, r["close"] if r["volume"]>0 else None))
                if cur.rowcount > 0: ins_n += 1
                else: sk_n += 1
            except Exception: sk_n += 1
        return ins_n, sk_n

    done = set(cp.get("done_ids", []))
    to_fetch = [s for s in low if s["instrument_id"] not in done][:BATCH_SIZE]
    P(f"  to fetch: {len(to_fetch)}")

    if to_fetch:
        fetched = {}
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futs = {ex.submit(fetch, s["instrument_id"]): s for s in to_fetch}
            cnt = 0
            for fut in as_completed(futs):
                s = futs[fut]
                try:
                    rows = fut.result()
                    if rows:
                        fetched[s["instrument_id"]] = rows
                        cnt += 1
                        if cnt % 10 == 0:
                            P(f"    fetched {cnt}/{len(to_fetch)}")
                except: cp.setdefault("failed_ids", []).append(s["instrument_id"])

        total_ins = 0; total_sk = 0
        for s in to_fetch:
            iid = s["instrument_id"]
            if iid in fetched:
                i, sk = insert_rows(iid, s["symbol"], fetched[iid], batch_id or 0)
                total_ins += i; total_sk += sk
                cp.setdefault("done_ids", []).append(iid)
        con.commit()
        P(f"  inserted: {total_ins}, skipped: {total_sk}")
        CHECKPOINT.write_text(json.dumps(cp, ensure_ascii=False))
        P(f"  checkpoint: {len(cp['done_ids'])} stocks done")
        P(f"  re-run to continue from here")

    if batch_id:
        try:
            cur.execute("UPDATE market_data_batches SET completed_at=CURRENT_TIMESTAMP WHERE batch_id=?", (batch_id,))
            con.commit()
        except: pass

# ۶. Codal probe
P("\n【۶】 Codal probe")
for url in ["https://search.codal.ir/api/search/v2/q?PageNumber=1&PageSize=10"]:
    txt = http_get(url, 15)
    if txt and len(txt) > 100:
        try:
            j = json.loads(txt)
            P(f"  ✓ JSON: {type(j).__name__}")
            if isinstance(j, dict): P(f"  keys: {list(j.keys())[:10]}")
        except: P(f"  HTML: {txt[:120]}")
    else:
        P(f"  ✗ {url[:70]}")

# ۷. Rahavard probe
P("\n【۷】 Rahavard365 probe")
for url in [
    "https://www.rahavard365.com/api/v1/symbols",
    "https://www.rahavard365.com/api/symbols/all",
]:
    txt = http_get(url, 15)
    if txt and len(txt) > 100:
        P(f"  ✓ {url[:70]}: {len(txt)} bytes")
        P(f"  sample: {txt[:150]}")
        break
    else:
        P(f"  ✗ {url[:70]}")

# ۸. Report
P("\n【۸】 Report")
P(f"  history total: {cur.execute('SELECT COUNT(*) FROM market_history_records').fetchone()[0]}")
P(f"  stocks done:   {len(cp.get('done_ids', []))}")
P(f"  stocks failed: {len(cp.get('failed_ids', []))}")
P(f"  checkpoint:    {CHECKPOINT}")

con.commit(); con.close()

# ۹. Rolling cleanup
P("\n【۹】 Rolling cleanup")
all_bk = sorted(Path("/storage/emulated/0").glob("BEHZAD_AI_DB_BACKUP_*"), key=lambda p: p.stat().st_mtime)
for b in all_bk[:-1]:
    if b.resolve() != BACKUP_DIR.resolve():
        P(f"  rm: {b.name}")
        shutil.rmtree(b, ignore_errors=True)
P(f"  kept: {BACKUP_DIR.name}")

(OUT / f"b3_report_{TS}.txt").write_text("\n".join(lines))
P(f"\n✅ B3 complete")
P(f"  run again to continue (checkpoint resumes)")
