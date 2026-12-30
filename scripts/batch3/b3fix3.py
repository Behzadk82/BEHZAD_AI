#!/usr/bin/env python3
"""
B3-FIX3 COMPLETE — UPSERT placeholder records + batch backfill
- UPDATE placeholders (volume=0) when TSETMC has real data
- INSERT new records for missing dates
- executemany for speed (10-100x faster than per-row)
- Batch of 100 stocks per run, checkpoint/resume
- Rolling backup (1 backup at a time)
- Integrity verify at end
- Flags: --no-backup (skip), --all (process all remaining in one run)
"""
import sqlite3, json, sys, subprocess, shutil, urllib.request, gzip, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch3")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

WORKERS = 4
BATCH_SIZE = 10000 if "--all" in sys.argv else 100
SKIP_BACKUP = "--no-backup" in sys.argv
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"

BACKUP_DIR = Path(f"/storage/emulated/0/BEHZAD_AI_DB_BACKUP_B3FIX3_{TS}")
BACKUP_DB = BACKUP_DIR / "pre.db"
CHECKPOINT = OUT / "checkpoint.json"

lines = []
def P(s=""):
    print(s, flush=True); lines.append(s)

def http_get(url, timeout=30):
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
            if data[:2] == b'\x1f\x8b':
                data = gzip.decompress(data)
            return data.decode("utf-8", errors="replace")
    except Exception:
        return None

def parse_history(txt):
    result = []
    if not txt: return result
    for line in txt.strip().split(";"):
        line = line.strip()
        if not line: continue
        parts = line.split("@")
        if len(parts) < 10: continue
        try:
            date_raw = parts[0].strip()
            if len(date_raw) != 8 or not date_raw.isdigit(): continue
            result.append({
                "date": date_raw,
                "high": float(parts[1] or 0), "low": float(parts[2] or 0),
                "open": float(parts[3] or 0), "close": float(parts[4] or 0),
                "prev": float(parts[5] or 0), "last": float(parts[6] or 0),
                "value": float(parts[7] or 0), "volume": float(parts[8] or 0),
                "trades": float(parts[9] or 0),
            })
        except Exception:
            continue
    return result

def fetch(ins):
    u = f"http://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx?i={ins}&Top=10000&A=0"
    return parse_history(http_get(u, 30))

P(f"═══ B3-FIX3 — {TS} (batch={BATCH_SIZE}, backup={'SKIP' if SKIP_BACKUP else 'YES'}) ═══")

if CHECKPOINT.exists():
    cp = json.loads(CHECKPOINT.read_text())
    cp.setdefault("done_ids", [])
    cp.setdefault("failed_ids", [])
else:
    cp = {"done_ids": [], "failed_ids": []}
P(f"  checkpoint: {len(cp['done_ids'])} done")

# ─── ۰. Process check
P("\n【۰】 Process check")
r = subprocess.run(["bash", "-c",
    "ps aux 2>/dev/null | grep -E 'sqlite3|b3fix' | grep -v grep | grep -v b3fix3"],
    capture_output=True, text=True)
if r.stdout.strip():
    P(r.stdout); sys.exit("STOP: active process")
P("  ✓")

# ─── ۱. Backup
P("\n【۱】 Backup")
free = shutil.disk_usage(MAIN).free
P(f"  free: {free/(1024**3):.1f} GiB")
if free < 8*(1024**3): sys.exit("STOP: free < 8 GiB")

sha_bk = None
if SKIP_BACKUP:
    P("  SKIPPED (--no-backup)")
    prevs = sorted(Path("/storage/emulated/0").glob("BEHZAD_AI_DB_BACKUP_*"),
                   key=lambda p: p.stat().st_mtime)
    if prevs:
        BACKUP_DIR = prevs[-1]
        BACKUP_DB = BACKUP_DIR / "pre.db"
        P(f"  using previous: {BACKUP_DIR.name}")
        if BACKUP_DB.exists():
            sha_bk = subprocess.run(["sha256sum", str(BACKUP_DB)],
                capture_output=True, text=True).stdout.split()[0]
    else:
        P("  ⚠ no previous backup, will proceed without")
else:
    t0 = time.time()
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=120)
    dst = sqlite3.connect(str(BACKUP_DB))
    src.backup(dst); dst.close(); src.close()
    P(f"  {BACKUP_DB} ({time.time()-t0:.0f}s)")
    sha_bk = subprocess.run(["sha256sum", str(BACKUP_DB)],
        capture_output=True, text=True).stdout.split()[0]
    (BACKUP_DIR/"sha256.txt").write_text(f"{sha_bk}  pre.db\n")
    P(f"  SHA: {sha_bk}")

    t0 = time.time()
    con_ro = sqlite3.connect(str(BACKUP_DB))
    ic = con_ro.execute("PRAGMA integrity_check").fetchone()[0]
    con_ro.close()
    if ic != "ok": sys.exit(f"STOP: backup integrity={ic}")
    P(f"  integrity: {ic} ({time.time()-t0:.0f}s)")

# ─── ۲. Connect
P("\n【۲】 Connect + WAL")
con = sqlite3.connect(str(MAIN), timeout=120)
con.execute("PRAGMA journal_mode=WAL")
con.execute("PRAGMA synchronous=NORMAL")
con.execute("PRAGMA busy_timeout=60000")
con.execute("PRAGMA wal_autocheckpoint=1000")
con.row_factory = sqlite3.Row
cur = con.cursor()

# ─── ۳. Batch
P("\n【۳】 Batch")
required = []
for c in cur.execute("PRAGMA table_info(market_data_batches)").fetchall():
    if c["notnull"] and c["dflt_value"] is None and not c["pk"]:
        required.append(c["name"])

row_data = {}
for name in required:
    nl = name.lower()
    if "dataset" in nl: row_data[name] = "daily_history_upsert"
    elif "source" in nl: row_data[name] = "tsetmc_old_scraper"
    elif "start" in nl: row_data[name] = datetime.now().isoformat()
    elif "status" in nl or "state" in nl: row_data[name] = "in_progress"
    else: row_data[name] = ""

batch_id = None
try:
    cn = ",".join(row_data.keys()); ph = ",".join(["?"]*len(row_data))
    cur.execute(f"INSERT INTO market_data_batches ({cn}) VALUES ({ph})",
                list(row_data.values()))
    batch_id = cur.lastrowid; con.commit()
    P(f"  batch_id: {batch_id}")
except Exception as e:
    P(f"  batch fail: {e}"); con.rollback()

# ─── ۴. Low coverage
P("\n【۴】 Low-coverage stocks")
q = """
    SELECT i.instrument_id, i.symbol,
           COUNT(h.history_id) as total_rows,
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
P(f"  total low-coverage: {len(low)}")

ph_count = cur.execute("SELECT COUNT(*) FROM market_history_records WHERE volume=0").fetchone()[0]
P(f"  placeholder records (volume=0): {ph_count}")

# ─── ۵. Backfill with UPSERT
P(f"\n【۵】 Backfill {BATCH_SIZE} stocks (UPSERT)")

UPDATE_SQL = """
    UPDATE market_history_records SET
        open_price=?, high_price=?, low_price=?, close_price=?,
        previous_close=?, volume=?, value=?, trade_count=?,
        last_price=?, quality_status='complete',
        batch_id=?, fetched_at=CURRENT_TIMESTAMP
    WHERE instrument_id=? AND source_date_raw=? AND volume=0
"""

INSERT_SQL = """
    INSERT OR IGNORE INTO market_history_records
    (instrument_id, symbol, source_id, source_record_id, source_date_raw,
     open_price, high_price, low_price, close_price, previous_close,
     volume, value, trade_count, price_unit, volume_unit, currency,
     adjustment_status, quality_status, batch_id, fetched_at, last_price)
    VALUES (?,?,?,?,?, ?,?,?,?,?, ?,?,?,?,?,?, ?,?,?,CURRENT_TIMESTAMP,?)
"""

done = set(cp["done_ids"])
to_fetch = [s for s in low if s["instrument_id"] not in done][:BATCH_SIZE]
P(f"  fetching: {len(to_fetch)}")

total_upd = total_ins = total_skp = total_err = 0
processed = 0

if to_fetch:
    # Fetch (parallel)
    P("  fetching from TSETMC...")
    fetched = {}
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(fetch, s["instrument_id"]): s for s in to_fetch}
        cnt = 0
        for fut in as_completed(futs):
            s = futs[fut]
            try:
                rows = fut.result()
                if rows: fetched[s["instrument_id"]] = rows
                cnt += 1
                if cnt % 20 == 0 or cnt == len(to_fetch):
                    P(f"    {cnt}/{len(to_fetch)} fetched")
            except:
                cp["failed_ids"].append(s["instrument_id"])
    P(f"  fetched: {len(fetched)} / {len(to_fetch)}")

    # Write (sequential, batched)
    P("  writing to DB...")
    for i, s in enumerate(to_fetch):
        iid = s["instrument_id"]
        sym = s["symbol"]

        if iid not in fetched:
            cp["failed_ids"].append(iid)
            continue

        ts_rows = fetched[iid]
        try:
            # UPDATE placeholders with real TS data
            update_data = [
                (r["open"], r["high"], r["low"], r["close"], r["prev"],
                 r["volume"], r["value"], r["trades"], r["last"],
                 batch_id or 0, iid, r["date"])
                for r in ts_rows if r["volume"] > 0
            ]
            upd = 0
            if update_data:
                cur.executemany(UPDATE_SQL, update_data)
                if cur.rowcount > 0:
                    upd = cur.rowcount

            # INSERT new records (all TS rows)
            insert_data = [
                (iid, sym, "tsetmc_old_scraper", f"{iid}:{r['date']}", r["date"],
                 r["open"], r["high"], r["low"], r["close"], r["prev"],
                 r["volume"], r["value"], r["trades"],
                 "IRR", "share", "IRR", "unknown",
                 "complete" if r["volume"] > 0 else "incomplete",
                 batch_id or 0, r["last"] if r["volume"] > 0 else None)
                for r in ts_rows
            ]
            ins = 0
            if insert_data:
                cur.executemany(INSERT_SQL, insert_data)
                if cur.rowcount > 0:
                    ins = cur.rowcount

            con.commit()

            skp = len(ts_rows) - upd - ins
            if skp < 0: skp = 0

            total_upd += upd; total_ins += ins; total_skp += skp
            cp["done_ids"].append(iid)
            processed += 1

            if (i + 1) % 10 == 0:
                P(f"    {i+1}/{len(to_fetch)}: upd={total_upd} ins={total_ins} skip={total_skp} err={total_err}")
                CHECKPOINT.write_text(json.dumps(cp, ensure_ascii=False, indent=2))

        except Exception as e:
            P(f"    ERROR {sym}: {e}")
            try: con.rollback()
            except: pass
            total_err += 1
            cp["failed_ids"].append(iid)

    CHECKPOINT.write_text(json.dumps(cp, ensure_ascii=False, indent=2))
    P(f"  done: processed={processed}")
    P(f"  upd={total_upd} ins={total_ins} skip={total_skp} err={total_err}")

# Complete batch
if batch_id:
    try:
        cur.execute("UPDATE market_data_batches SET completed_at=CURRENT_TIMESTAMP, status='completed' WHERE batch_id=?", (batch_id,))
        con.commit()
    except: pass

# ─── ۶. Verify
P("\n【۶】 Verify")
P(f"  history total: {cur.execute('SELECT COUNT(*) FROM market_history_records').fetchone()[0]}")
P(f"  volume>0:      {cur.execute('SELECT COUNT(*) FROM market_history_records WHERE volume>0').fetchone()[0]}")
P(f"  volume=0:      {cur.execute('SELECT COUNT(*) FROM market_history_records WHERE volume=0').fetchone()[0]}")
P(f"  stocks done:   {len(cp['done_ids'])}")
P(f"  remaining:     {len(low) - len(cp['done_ids'])}")

if processed > 0:
    P("\n  نمونه سهام اصلاح‌شده در این اجرا (۵ مورد):")
    for iid in cp["done_ids"][-5:]:
        r = cur.execute("""
            SELECT symbol,
                   COUNT(*) as total,
                   SUM(CASE WHEN volume>0 THEN 1 ELSE 0 END) as traded
            FROM market_history_records WHERE instrument_id=?
        """, (iid,)).fetchone()
        if r:
            P(f"    {r['symbol']:<15} traded={r['traded'] or 0} / total={r['total']}")

con.commit()
con.close()

# ─── ۷. Integrity
P("\n【۷】 integrity_check (10-20 min)")
t0 = time.time()
con_ro = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=600)
ic = con_ro.execute("PRAGMA integrity_check").fetchone()[0]
con_ro.close()
P(f"  {ic} ({time.time()-t0:.0f}s)")
if ic != "ok":
    P(f"FAIL: backup={BACKUP_DB}")
    sys.exit(1)

# ─── ۸. Rolling cleanup
if not SKIP_BACKUP:
    P("\n【۸】 Rolling cleanup")
    all_bk = sorted(Path("/storage/emulated/0").glob("BEHZAD_AI_DB_BACKUP_*"),
                    key=lambda p: p.stat().st_mtime)
    for b in all_bk:
        if b.resolve() != BACKUP_DIR.resolve():
            P(f"  rm: {b.name}")
            shutil.rmtree(b, ignore_errors=True)
    P(f"  kept: {BACKUP_DIR.name}")
else:
    P("\n【۸】 Rolling cleanup: SKIPPED")

# ─── ۹. Final
sha_main = subprocess.run(["sha256sum", str(MAIN)],
    capture_output=True, text=True).stdout.split()[0]
P(f"\n  SHA main:   {sha_main}")
if sha_bk:
    P(f"  SHA backup: {sha_bk}")
P(f"  backup:     {BACKUP_DIR}")

(OUT / f"b3fix3_report_{TS}.txt").write_text("\n".join(lines))

P(f"\n✅ B3-FIX3 COMPLETE")
P(f"  remaining: {len(low) - len(cp['done_ids'])} stocks")
P(f"  → run again to continue")
