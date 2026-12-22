#!/usr/bin/env python3
"""B3-FIX2: @ separator + 10-field parse + row_factory + backfill 50 stocks"""
import sqlite3, json, sys, subprocess, shutil, urllib.request, gzip
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch3")
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP_DIR = Path(f"/storage/emulated/0/BEHZAD_AI_DB_BACKUP_B3FIX2_{TS}")
BACKUP_DB = BACKUP_DIR / "pre.db"
CHECKPOINT = OUT / "checkpoint.json"

WORKERS = 5
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"
PERSIAN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
BATCH_SIZE = 50

lines = []
def P(s=""):
    print(s, flush=True); lines.append(s)

def to_en(s):
    return (s or "").translate(PERSIAN)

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
    """Format: date@high@low@open@close@prev@last@value@volume@trades"""
    result = []
    if not txt: return result
    for line in txt.strip().split(";"):
        line = line.strip()
        if not line: continue
        parts = line.split("@")
        if len(parts) < 10: continue
        try:
            date_raw = to_en(parts[0].strip())
            if len(date_raw) != 8 or not date_raw.isdigit(): continue
            result.append({
                "date": date_raw,
                "high": float(to_en(parts[1]) or 0),
                "low": float(to_en(parts[2]) or 0),
                "open": float(to_en(parts[3]) or 0),
                "close": float(to_en(parts[4]) or 0),
                "prev": float(to_en(parts[5]) or 0),
                "last": float(to_en(parts[6]) or 0),
                "value": float(to_en(parts[7]) or 0),
                "volume": float(to_en(parts[8]) or 0),
                "trades": float(to_en(parts[9]) or 0),
            })
        except Exception:
            continue
    return result

def fetch(ins):
    u = f"http://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx?i={ins}&Top=10000&A=0"
    return parse_history(http_get(u, 30))

P(f"═══ B3-FIX2 — {TS} ═══")

if CHECKPOINT.exists():
    cp = json.loads(CHECKPOINT.read_text())
    cp.setdefault("done_ids", [])
    cp.setdefault("failed_ids", [])
else:
    cp = {"done_ids": [], "failed_ids": []}
P(f"  checkpoint: {len(cp['done_ids'])} done")

P("\n【۰】 Process check")
r = subprocess.run(["bash","-c","ps aux 2>/dev/null | grep -E 'behzad_ai|sqlite3' | grep -v grep | grep -v b3fix2"], capture_output=True, text=True)
if r.stdout.strip(): P(r.stdout); sys.exit("STOP")
P("  ✓")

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

P("\n【۲】 TSETMC test")
txt = http_get("http://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx?i=46348559193224090&Top=100&A=0", 20)
if not txt: sys.exit("TSETMC unavailable")
P(f"  decoded: {len(txt)}")
P(f"  sample: {txt[:200]}")
test_rows = parse_history(txt)
P(f"  parsed: {len(test_rows)}")
if test_rows:
    r0 = test_rows[0]
    P(f"  first: date={r0['date']} O={r0['open']} H={r0['high']} L={r0['low']} C={r0['close']} prev={r0['prev']} last={r0['last']} V={r0['volume']} T={r0['trades']}")
    P(f"  VWAP={r0['value']/r0['volume']:.2f} (between L={r0['low']} and H={r0['high']})")

P("\n【۳】 Batch + stocks")
con = sqlite3.connect(str(MAIN), timeout=60)
con.execute("PRAGMA journal_mode=WAL")
con.row_factory = sqlite3.Row
cur = con.cursor()

required = []
for c in cur.execute("PRAGMA table_info(market_data_batches)").fetchall():
    if c["notnull"] and c["dflt_value"] is None and not c["pk"]:
        required.append(c["name"])

row_data = {}
for name in required:
    nl = name.lower()
    if "dataset" in nl: row_data[name] = "daily_history_backfill"
    elif "source" in nl: row_data[name] = "tsetmc_old_scraper"
    elif "start" in nl: row_data[name] = datetime.now().isoformat()
    elif "status" in nl or "state" in nl: row_data[name] = "in_progress"
    else: row_data[name] = ""

batch_id = None
try:
    cn = ",".join(row_data.keys()); ph = ",".join(["?"]*len(row_data))
    cur.execute(f"INSERT INTO market_data_batches ({cn}) VALUES ({ph})", list(row_data.values()))
    batch_id = cur.lastrowid; con.commit()
    P(f"  batch_id: {batch_id}")
except Exception as e:
    P(f"  batch fail: {e}"); con.rollback()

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
P(f"  low coverage: {len(low)}")
if low:
    P(f"  sample: {low[0]['symbol']} ({low[0]['instrument_id']}) traded={low[0]['traded']}")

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
                  bid, r["last"] if r["volume"]>0 else None))
            if cur.rowcount > 0: ins_n += 1
            else: sk_n += 1
        except Exception:
            sk_n += 1
    return ins_n, sk_n

P(f"\n【۴】 Backfill 50")
done = set(cp["done_ids"])
to_fetch = [s for s in low if s["instrument_id"] not in done][:BATCH_SIZE]
P(f"  fetching: {len(to_fetch)}")

total_ins = 0; total_sk = 0
if to_fetch:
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
                if cnt % 10 == 0 or cnt == len(to_fetch):
                    P(f"    {cnt}/{len(to_fetch)}")
            except: cp["failed_ids"].append(s["instrument_id"])
    for s in to_fetch:
        iid = s["instrument_id"]
        if iid in fetched:
            i, sk = insert_rows(iid, s["symbol"], fetched[iid], batch_id or 0)
            total_ins += i; total_sk += sk
            cp["done_ids"].append(iid)
    con.commit()
    P(f"  inserted: {total_ins}, skipped: {total_sk}")
    CHECKPOINT.write_text(json.dumps(cp, ensure_ascii=False, indent=2))
    P(f"  checkpoint: {len(cp['done_ids'])} done")

if batch_id:
    try:
        cur.execute("UPDATE market_data_batches SET completed_at=CURRENT_TIMESTAMP, status='completed' WHERE batch_id=?", (batch_id,))
        con.commit()
    except: pass

P("\n【۵】 Report")
P(f"  history total: {cur.execute('SELECT COUNT(*) FROM market_history_records').fetchone()[0]}")
P(f"  stocks done:   {len(cp['done_ids'])}")
P(f"  remaining:     {len(low) - len(cp['done_ids'])}")
P("\n  نمونه رکورد جدید (آخرین):")
for r in cur.execute("SELECT symbol,source_date_raw,open_price,high_price,low_price,close_price,volume,last_price FROM market_history_records WHERE source_id='tsetmc_old_scraper' ORDER BY history_id DESC LIMIT 5"):
    P(f"    {r['symbol']:<15} {r['source_date_raw']} O={r['open_price']} H={r['high_price']} L={r['low_price']} C={r['close_price']} V={r['volume']} last={r['last_price']}")

q_bad = cur.execute("""
    SELECT COUNT(*) FROM market_history_records
    WHERE source_id='tsetmc_old_scraper' AND volume > 0
      AND (high_price < low_price OR high_price < open_price OR high_price < close_price
           OR low_price > open_price OR low_price > close_price)
""").fetchone()[0]
P(f"\n  OHLC invalid: {q_bad}")

dups = cur.execute("""
    SELECT COUNT(*) FROM (
        SELECT instrument_id, source_date_raw, COUNT(*) as c
        FROM market_history_records
        GROUP BY instrument_id, source_date_raw HAVING c > 1
    )
""").fetchone()[0]
P(f"  duplicates (inst+date): {dups}")

con.commit(); con.close()

P("\n【۶】 Rolling cleanup")
all_bk = sorted(Path("/storage/emulated/0").glob("BEHZAD_AI_DB_BACKUP_*"), key=lambda p: p.stat().st_mtime)
for b in all_bk:
    if b.resolve() != BACKUP_DIR.resolve():
        P(f"  rm: {b.name}")
        shutil.rmtree(b, ignore_errors=True)
P(f"  kept: {BACKUP_DIR.name}")

(OUT / f"b3fix2_report_{TS}.txt").write_text("\n".join(lines))
P(f"\n✅ B3-FIX2 COMPLETE")
P(f"  next run: {len(low) - len(cp['done_ids'])} remaining")
P(f"  backup: {BACKUP_DIR.name}")
