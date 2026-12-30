#!/usr/bin/env python3
"""B3-FIX: gzip-aware TSETMC backfill + dynamic batch schema."""
import sqlite3, json, sys, subprocess, shutil, urllib.request, time, gzip
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch3")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP_DIR = Path(f"/storage/emulated/0/BEHZAD_AI_DB_BACKUP_B3FIX_{TS}")
BACKUP_DB = BACKUP_DIR / "pre.db"
CHECKPOINT = OUT / "checkpoint.json"

WORKERS = 5
TIMEOUT = 30
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"
PERSIAN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
BATCH_SIZE = 50

lines = []
def P(s=""):
    print(s, flush=True); lines.append(s)

def to_en(s):
    return (s or "").translate(PERSIAN)

def http_get(url, timeout=TIMEOUT):
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept-Encoding": "gzip, deflate",
        })
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
            if data[:2] == b'\x1f\x8b':
                data = gzip.decompress(data)
            return data.decode("utf-8", errors="replace")
    except Exception:
        return None

P(f"═══ B3-FIX — {TS} ═══")

# Load/init checkpoint
if CHECKPOINT.exists():
    cp = json.loads(CHECKPOINT.read_text())
    if not cp.get("done_ids"):
        cp["failed_ids"] = []
    P(f"  checkpoint: {len(cp.get('done_ids', []))} done")
else:
    cp = {"done_ids": [], "failed_ids": []}

# ۰. Process check
P("\n【۰】 Process check")
r = subprocess.run(["bash","-c","ps aux 2>/dev/null | grep -E 'behzad_ai|sqlite3' | grep -v grep | grep -v b3fix"], capture_output=True, text=True)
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

# ۲. TSETMC test with gzip
P("\n【۲】 TSETMC test (gzip-aware)")
test_url = "http://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx?i=46348559193224090&Top=100&A=0"
txt = http_get(test_url, 20)
if not txt:
    sys.exit("TSETMC unavailable")
P(f"  decoded length: {len(txt)}")
P(f"  sample: {txt[:200]}")

# Verify format
test_lines = [l for l in txt.split(";") if l.strip()]
P(f"  records: {len(test_lines)}")
if test_lines:
    P(f"  first record: {test_lines[0]}")

# ۳. Connect + schema
P("\n【۳】 Schema")
con = sqlite3.connect(str(MAIN), timeout=60)
con.execute("PRAGMA journal_mode=WAL")
cur = con.cursor()

sql_batches = cur.execute("SELECT sql FROM sqlite_master WHERE name='market_data_batches'").fetchone()
P(f"  market_data_batches SQL: {(sql_batches[0] if sql_batches else '?')[:300]}")

cols = cur.execute("PRAGMA table_info(market_data_batches)").fetchall()
required = []
P(f"\n  required (NOT NULL, no default):")
for cid, name, typ, notnull, dflt, pk in cols:
    if notnull and dflt is None and not pk:
        required.append(name)
        P(f"    ⚠ {name} ({typ})")

def make_batch(source_id):
    if not required:
        cur.execute("INSERT INTO market_data_batches (source_id) VALUES (?)", (source_id,))
        return cur.lastrowid
    row = {}
    for name in required:
        nl = name.lower()
        if "dataset" in nl or ("type" in nl and "source" not in nl):
            row[name] = "daily_history_backfill"
        elif "source" in nl:
            row[name] = source_id
        elif "start" in nl or "created" in nl or "time" in nl:
            row[name] = datetime.now().isoformat()
        elif "status" in nl or "state" in nl:
            row[name] = "in_progress"
        else:
            row[name] = ""
    cn = ",".join(row.keys())
    ph = ",".join(["?"]*len(row))
    cur.execute(f"INSERT INTO market_data_batches ({cn}) VALUES ({ph})", list(row.values()))
    return cur.lastrowid

batch_id = None
try:
    batch_id = make_batch("tsetmc_old_scraper")
    con.commit()
    P(f"\n  batch_id: {batch_id}")
except Exception as e:
    P(f"\n  ⚠ batch insert failed: {e}")
    P(f"  → continuing with batch_id=NULL")
    con.rollback()
    batch_id = None

# ۴. Low-coverage stocks
P("\n【۴】 Low-coverage stocks")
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
P(f"  total: {len(low)}")

# ۵. Parse + fetch helpers
def parse_history(txt):
    result = []
    if not txt: return result
    for line in txt.strip().split(";"):
        line = line.strip()
        if not line: continue
        parts = line.split(",")
        if len(parts) < 9: continue
        try:
            date_raw = to_en(parts[0].strip())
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
    url = f"http://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx?i={ins}&Top=10000&A=0"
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
        except Exception:
            sk_n += 1
    return ins_n, sk_n

# ۶. Backfill
P(f"\n【۶】 Backfill ({BATCH_SIZE} stocks)")
done = set(cp.get("done_ids", []))
to_fetch = [s for s in low if s["instrument_id"] not in done][:BATCH_SIZE]
P(f"  remaining: {len(low) - len(done)}, fetching: {len(to_fetch)}")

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
                if cnt % 10 == 0 or cnt == len(to_fetch):
                    P(f"    {cnt}/{len(to_fetch)} fetched")
            except Exception:
                cp.setdefault("failed_ids", []).append(s["instrument_id"])

    total_ins = 0; total_sk = 0
    for s in to_fetch:
        iid = s["instrument_id"]
        if iid in fetched:
            i, sk = insert_rows(iid, s["symbol"], fetched[iid], batch_id or 0)
            total_ins += i; total_sk += sk
            cp.setdefault("done_ids", []).append(iid)
        else:
            cp.setdefault("failed_ids", []).append(iid)
    con.commit()
    P(f"  inserted: {total_ins}, skipped: {total_sk}")
    CHECKPOINT.write_text(json.dumps(cp, ensure_ascii=False))
    P(f"  checkpoint: {len(cp['done_ids'])} done")

# Complete batch
if batch_id:
    try:
        batch_cols = [c[1] for c in cur.execute("PRAGMA table_info(market_data_batches)").fetchall()]
        for end_col in ["completed_at","finished_at","ended_at"]:
            if end_col in batch_cols:
                cur.execute(f"UPDATE market_data_batches SET {end_col}=CURRENT_TIMESTAMP WHERE batch_id=?", (batch_id,))
                break
        for st in ["status","state"]:
            if st in batch_cols:
                cur.execute(f"UPDATE market_data_batches SET {st}='completed' WHERE batch_id=?", (batch_id,))
                break
        con.commit()
    except: pass

# ۷. Report
P("\n【۷】 Report")
P(f"  history total: {cur.execute('SELECT COUNT(*) FROM market_history_records').fetchone()[0]}")
P(f"  stocks done:   {len(cp.get('done_ids', []))}")
P(f"  stocks failed: {len(cp.get('failed_ids', []))}")
P(f"  remaining:     {len(low) - len(cp.get('done_ids', []))}")

# Sample new records
P("\n  نمونه رکورد جدید (آخرین):")
for r in cur.execute("SELECT symbol,source_date_raw,open_price,close_price,volume,last_price FROM market_history_records WHERE source_id='tsetmc_old_scraper' ORDER BY history_id DESC LIMIT 5"):
    P(f"    {r[0]:<15} {r[1]} O={r[2]} C={r[3]} V={r[4]} last={r[5]}")

con.commit(); con.close()

# ۸. Rolling cleanup
P("\n【۸】 Rolling cleanup")
all_bk = sorted(Path("/storage/emulated/0").glob("BEHZAD_AI_DB_BACKUP_*"), key=lambda p: p.stat().st_mtime)
for b in all_bk:
    if b.resolve() != BACKUP_DIR.resolve():
        P(f"  rm: {b.name}")
        shutil.rmtree(b, ignore_errors=True)
P(f"  kept: {BACKUP_DIR.name}")

(OUT / f"b3fix_report_{TS}.txt").write_text("\n".join(lines))
P(f"\n✅ B3-FIX COMPLETE")
P(f"  next run: {len(low) - len(cp.get('done_ids', []))} stocks remaining")
P(f"  backup:   {BACKUP_DIR.name}")
