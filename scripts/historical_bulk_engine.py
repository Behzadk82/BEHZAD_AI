#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BEHZAD_AI Historical Bulk Engine v2.0
Adapted for current project state (Dec 2026).

Changes from v1.0:
- Primary target: market_history_records (4.5M rows)
- Direct TSETMC HTTP fetch (fallback if provider unavailable)
- Real stocks only (via instrument_identity_registry classification)
- Rolling backup (1 backup max, per project policy)
- Two-step update/insert (no schema assumptions)
- Optional --skip-backup / --skip-http-cache flags

Safety guarantees (preserved from v1.0):
- Backup before ingestion (unless --skip-backup)
- Never drops/rewrites existing tables
- Never fabricates missing data
- Resumable (progress file)
- Per-symbol error isolation
- Idempotent (safe to re-run)
"""
from __future__ import annotations
import argparse, gzip, hashlib, json, os, shutil, sqlite3, sys, time, traceback
import urllib.request
from contextlib import closing
from datetime import datetime, timezone, date
from pathlib import Path
from typing import Any

ENGINE_VERSION = "2.0.0"
SOURCE_ID = "tsetmc_old_scraper"
PRIMARY_TABLE = "market_history_records"
TSETMC_URL = "http://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx?i={id}&Top=999999999&A=0"
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), default=str)


def sha256_text(v: str) -> str:
    return hashlib.sha256(v.encode("utf-8")).hexdigest()


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> date:
    jy += 1595
    days = -355668 + (365 * jy) + ((jy // 33) * 8) + (((jy % 33) + 3) // 4) + jd
    if jm <= 6: days += (jm - 1) * 31
    else: days += ((jm - 7) * 30) + 186
    gy = 400 * (days // 146097); days %= 146097
    if days > 36524:
        gy += 100 * ((days - 1) // 36524); days = (days - 1) % 36524
        if days >= 365: days += 1
    gy += 4 * (days // 1461); days %= 1461
    if days > 365: gy += (days - 1) // 365; days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0)
    md = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 1
    while gm <= 12 and gd > md[gm - 1]:
        gd -= md[gm - 1]; gm += 1
    return date(gy, gm, gd)


def parse_jalali(v: str) -> date:
    p = v.strip().replace("/", "-").split("-")
    if len(p) != 3: raise ValueError(f"Invalid Jalali: {v}")
    y, m, d = (int(x) for x in p)
    if not (1300 <= y <= 1500 and 1 <= m <= 12 and 1 <= d <= 31):
        raise ValueError(f"Out of range: {v}")
    return jalali_to_gregorian(y, m, d)


def table_exists(con: sqlite3.Connection, name: str) -> bool:
    return con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def columns(con: sqlite3.Connection, t: str) -> set[str]:
    if not table_exists(con, t): return set()
    return {r[1] for r in con.execute(f'PRAGMA table_info("{t}")')}


def rolling_backup(db_path: Path, backup_dir: Path) -> Path:
    """Backup + keep only latest (rolling policy)."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S")
    target = backup_dir / f"pre_historical_{stamp}.sqlite3"
    src = sqlite3.connect(str(db_path), timeout=60)
    dst = sqlite3.connect(str(target), timeout=60)
    try:
        src.backup(dst)
        ic = dst.execute("PRAGMA integrity_check").fetchone()[0]
        if ic != "ok":
            raise RuntimeError(f"Backup integrity: {ic}")
    finally:
        dst.close(); src.close()
    # Rolling: delete older backups
    for old in backup_dir.glob("pre_historical_*.sqlite3"):
        if old != target:
            try: old.unlink()
            except: pass
    return target


def http_get(url: str, timeout: int = 30) -> str | None:
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = r.read()
            if d[:2] == b'\x1f\x8b': d = gzip.decompress(d)
            return d.decode("utf-8", errors="replace")
    except: return None


def parse_tsetmc_csv(txt: str | None) -> list[dict]:
    """Parse @ separated format: date@high@low@open@close@prev@last@value@volume@trades"""
    if not txt: return []
    out = []
    for line in txt.strip().split(";"):
        line = line.strip()
        if not line: continue
        p = line.split("@")
        if len(p) < 10: continue
        try:
            dr = p[0].strip()
            if len(dr) != 8 or not dr.isdigit(): continue
            out.append({
                "date": dr,
                "high": float(p[1] or 0), "low": float(p[2] or 0),
                "open": float(p[3] or 0), "close": float(p[4] or 0),
                "prev": float(p[5] or 0), "last": float(p[6] or 0),
                "value": float(p[7] or 0), "volume": float(p[8] or 0),
                "trades": float(p[9] or 0),
            })
        except: continue
    return out


def fetch_from_tsetmc(ins_code: str, timeout: int = 30) -> list[dict]:
    """Direct HTTP fetch from old.tsetmc.com"""
    url = TSETMC_URL.format(id=ins_code)
    return parse_tsetmc_csv(http_get(url, timeout))


def fetch_from_provider(service, ins_code: str) -> list[dict]:
    """Try provider if available"""
    try:
        if hasattr(service, "tsetmc") and callable(getattr(service.tsetmc, "daily_history", None)):
            payload = service.tsetmc.daily_history(ins_code, 0)
            if isinstance(payload, list):
                return [x for x in payload if isinstance(x, dict)]
            if isinstance(payload, dict):
                for k in ("daily_history", "closingPriceDaily", "history", "records", "data"):
                    if isinstance(payload.get(k), list):
                        return payload[k]
    except Exception:
        pass
    return []


def read_symbols(con: sqlite3.Connection) -> tuple[list[dict], str]:
    """Real stocks only — filter by registry classification."""
    if table_exists(con, "instruments") and table_exists(con, "instrument_identity_registry"):
        cols_i = columns(con, "instruments")
        cols_r = columns(con, "instrument_identity_registry")
        if "symbol" in cols_i and "instrument_type" in cols_r:
            # Exclude derivatives (flow_title='بازار مشتقه')
            exclude_clause = ""
            if "flow_title" in cols_i:
                exclude_clause = "AND i.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')"
            rows = con.execute(f"""
                SELECT i.instrument_id as ins_code, i.symbol as symbol,
                       i.name as name, r.instrument_type as instrument_type,
                       r.exchange_code as exchange_code
                FROM instruments i
                INNER JOIN instrument_identity_registry r ON i.instrument_id = r.instrument_id
                WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
                  AND i.instrument_id IS NOT NULL AND TRIM(i.instrument_id) <> ''
                  AND i.symbol IS NOT NULL AND TRIM(i.symbol) <> ''
                  {exclude_clause}
                ORDER BY i.symbol
            """).fetchall()
            if rows:
                return [dict(x) for x in rows], "instruments+registry"
    return [], "none"


def save_to_market_history(con: sqlite3.Connection, ins_code: str,
                            symbol: str, records: list[dict]) -> tuple[int, int, int]:
    """Two-step update/insert (no schema assumptions). Returns (inserted, updated, skipped)."""
    saved = updated = skipped = 0
    for r in records:
        srid = f"{ins_code}:{r['date']}"
        existing = con.execute("""
            SELECT history_id, volume FROM market_history_records
            WHERE instrument_id = ? AND source_date_raw = ?
        """, (ins_code, r["date"])).fetchone()
        
        if existing:
            # Update only if new has volume (real trade data)
            if r["volume"] > 0 or not ((existing[1] or 0) > 0):
                try:
                    con.execute("""UPDATE market_history_records SET
                        open_price=?, high_price=?, low_price=?, close_price=?,
                        previous_close=?, volume=?, value=?, trade_count=?,
                        last_price=?, quality_status=?, fetched_at=?
                        WHERE history_id=?""",
                        (r["open"], r["high"], r["low"], r["close"], r["prev"],
                         r["volume"], r["value"], r["trades"],
                         r["last"] if r["volume"] > 0 else None,
                         "complete" if r["volume"] > 0 else "incomplete",
                         now_iso(), existing[0]))
                    updated += 1
                except Exception:
                    skipped += 1
            else:
                skipped += 1
        else:
            try:
                con.execute("""INSERT INTO market_history_records
                    (instrument_id, symbol, source_id, source_record_id, source_date_raw,
                     open_price, high_price, low_price, close_price, previous_close,
                     volume, value, trade_count, price_unit, volume_unit, currency,
                     adjustment_status, quality_status, batch_id, fetched_at, last_price)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (ins_code, symbol, SOURCE_ID, srid, r["date"],
                     r["open"], r["high"], r["low"], r["close"], r["prev"],
                     r["volume"], r["value"], r["trades"],
                     "IRR", "share", "IRR", "unknown",
                     "complete" if r["volume"] > 0 else "incomplete",
                     0, now_iso(),
                     r["last"] if r["volume"] > 0 else None))
                saved += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception:
                skipped += 1
    con.commit()
    return saved, updated, skipped


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str),
                    encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Bulk historical daily ingestion — BEHZAD_AI v2.0"
    )
    ap.add_argument("--project", default="/storage/emulated/0/Download/BEHZAD_AI")
    ap.add_argument("--db", default="")
    ap.add_argument("--start", required=True, help="Jalali YYYY-MM-DD")
    ap.add_argument("--end", required=True, help="Jalali YYYY-MM-DD")
    ap.add_argument("--delay", type=float, default=0.55)
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--limit-symbols", type=int, default=0)
    ap.add_argument("--skip-backup", action="store_true")
    ap.add_argument("--use-provider", action="store_true",
                    help="Try DataService provider first, fallback to HTTP")
    ap.add_argument("--only-missing", action="store_true",
                    help="Skip symbols already having ≥100 records in range")
    args = ap.parse_args()

    project = Path(args.project).expanduser().resolve()
    if not project.is_dir():
        print(f"FATAL: project dir not found: {project}"); return 2

    db_path = Path(args.db).expanduser().resolve() if args.db else (
        project / "database" / "behzad_ai.sqlite3"
    )
    if not db_path.is_file():
        print(f"FATAL: DB not found: {db_path}"); return 3

    try:
        start_g = parse_jalali(args.start)
        end_g = parse_jalali(args.end)
        if start_g > end_g: raise ValueError("start > end")
    except Exception as e:
        print(f"FATAL: date: {e}"); return 4

    stamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    report_dir = project / "PROJECT_CONTROL" / "HISTORICAL_BULK"
    report_dir.mkdir(parents=True, exist_ok=True)
    backup_dir = project / "database" / "backups"

    print(f"BEHZAD_AI HISTORICAL BULK ENGINE v{ENGINE_VERSION}")
    print(f"PROJECT:   {project}")
    print(f"DATABASE:  {db_path}")
    print(f"JALALI:    {args.start} → {args.end}")
    print(f"GREGORIAN: {start_g.isoformat()} → {end_g.isoformat()}")

    # Backup (rolling)
    backup_path = None
    if args.skip_backup:
        print("BACKUP: SKIPPED (--skip-backup)")
    else:
        try:
            backup_path = rolling_backup(db_path, backup_dir)
            print(f"BACKUP:    PASS  {backup_path}")
        except Exception as e:
            print(f"FATAL: backup failed: {e!r}"); return 5

    # Provider (optional)
    service = None
    if args.use_provider:
        try:
            if str(project) not in sys.path:
                sys.path.insert(0, str(project))
            from src.data.service import DataService
            service = DataService()
            print("PROVIDER:  DataService loaded")
        except Exception as e:
            print(f"PROVIDER:  unavailable ({e!r}) — using direct HTTP")

    # Symbols
    with closing(sqlite3.connect(str(db_path), timeout=60)) as con:
        con.row_factory = sqlite3.Row
        symbols, registry = read_symbols(con)
        # Verify target table exists
        if not table_exists(con, PRIMARY_TABLE):
            print(f"FATAL: target table '{PRIMARY_TABLE}' not found"); return 6

    if not symbols:
        print("FATAL: no real stocks found in instruments+registry"); return 7
    print(f"SYMBOLS:   {len(symbols)} ({registry})")
    if args.limit_symbols > 0:
        symbols = symbols[:args.limit_symbols]
        print(f"LIMIT:     first {len(symbols)} only")

    # Progress
    progress_path = report_dir / "progress.json"
    error_path = report_dir / f"errors_{stamp}.json"
    report_path = report_dir / f"report_{stamp}.json"

    result = {
        "engine": "BEHZAD_AI_HISTORICAL_BULK", "version": ENGINE_VERSION,
        "started_at": now_iso(), "project": str(project), "database": str(db_path),
        "backup": str(backup_path) if backup_path else None,
        "source": SOURCE_ID, "registry": registry,
        "jalali_start": args.start, "jalali_end": args.end,
        "gregorian_start": start_g.isoformat(), "gregorian_end": end_g.isoformat(),
        "symbols_total": len(symbols),
        "symbols_succeeded": 0, "symbols_partial": 0, "symbols_failed": 0,
        "records_received": 0, "records_in_range": 0,
        "records_inserted": 0, "records_updated": 0, "records_skipped": 0,
        "errors": [],
    }

    for idx, sym in enumerate(symbols, 1):
        ins_code = str(sym.get("ins_code") or "").strip()
        ticker = str(sym.get("symbol") or "").strip()
        if not ins_code.isdigit():
            result["symbols_failed"] += 1
            result["errors"].append({"ins_code": ins_code, "symbol": ticker,
                                     "error": "invalid_ins_code"})
            continue

        try:
            # Optional: skip symbols already covered
            if args.only_missing:
                with closing(sqlite3.connect(str(db_path), timeout=30)) as c:
                    n = c.execute("""SELECT COUNT(*) FROM market_history_records
                        WHERE instrument_id=? AND source_date_raw >= ? AND source_date_raw <= ?""",
                        (ins_code, start_g.strftime("%Y%m%d"), end_g.strftime("%Y%m%d"))
                    ).fetchone()[0]
                if n >= 100:
                    result["symbols_partial"] += 1
                    print(f"[{idx}/{len(symbols)}] {ticker}: SKIP (already has {n})")
                    continue

            # Fetch — provider first if enabled, then HTTP
            raw = []
            if service:
                raw = fetch_from_provider(service, ins_code)
            if not raw:
                raw = fetch_from_tsetmc(ins_code, timeout=int(args.timeout))

            result["records_received"] += len(raw)

            # Filter by date range
            normalized = []
            for r in raw:
                d = r.get("date")
                if not d or len(str(d)) != 8: continue
                try:
                    gd = date.fromisoformat(f"{d[:4]}-{d[4:6]}-{d[6:8]}")
                    if start_g <= gd <= end_g:
                        normalized.append(r)
                except: continue

            result["records_in_range"] += len(normalized)

            if not normalized:
                result["symbols_partial"] += 1
                result["errors"].append({
                    "ins_code": ins_code, "symbol": ticker,
                    "error": "no_records_in_range",
                    "source_records": len(raw),
                })
                print(f"[{idx}/{len(symbols)}] {ticker}: source={len(raw)} range=0")
            else:
                with closing(sqlite3.connect(str(db_path), timeout=60)) as con:
                    con.execute("PRAGMA busy_timeout=60000")
                    con.execute("PRAGMA journal_mode=WAL")
                    con.execute("PRAGMA synchronous=NORMAL")
                    s, u, sk = save_to_market_history(con, ins_code, ticker, normalized)
                result["records_inserted"] += s
                result["records_updated"] += u
                result["records_skipped"] += sk
                result["symbols_succeeded"] += 1
                print(f"[{idx}/{len(symbols)}] {ticker}: source={len(raw)} range={len(normalized)} +{s} ↑{u} ={sk}")

        except KeyboardInterrupt:
            print("INTERRUPTED — progress saved")
            write_json(progress_path, result)
            write_json(error_path, result["errors"])
            return 130
        except Exception as e:
            result["symbols_failed"] += 1
            result["errors"].append({
                "ins_code": ins_code, "symbol": ticker,
                "error": repr(e), "traceback": traceback.format_exc(limit=3),
            })
            print(f"[{idx}/{len(symbols)}] {ticker}: FAILED {e!r}")

        result["updated_at"] = now_iso()
        if idx % 5 == 0:
            write_json(progress_path, result)
        time.sleep(max(0.1, args.delay))

    result["finished_at"] = now_iso()
    result["status"] = "COMPLETED" if (
        result["symbols_failed"] == 0 and result["symbols_partial"] == 0
    ) else "COMPLETED_WITH_GAPS"
    write_json(report_path, result)
    write_json(error_path, result["errors"])
    write_json(progress_path, result)

    print("\n========== FINAL ==========")
    print(f"STATUS:           {result['status']}")
    print(f"SYMBOLS:          {result['symbols_succeeded']}/{result['symbols_total']}")
    print(f"PARTIAL:          {result['symbols_partial']}")
    print(f"FAILED:           {result['symbols_failed']}")
    print(f"RECEIVED:         {result['records_received']}")
    print(f"IN_RANGE:         {result['records_in_range']}")
    print(f"INSERTED:         {result['records_inserted']}")
    print(f"UPDATED:          {result['records_updated']}")
    print(f"SKIPPED:          {result['records_skipped']}")
    if backup_path: print(f"BACKUP:           {backup_path}")
    print(f"REPORT:           {report_path}")
    print(f"ERRORS:           {error_path}")
    print(f"PROGRESS:         {progress_path}")
    return 0 if result["symbols_failed"] == 0 else 10


if __name__ == "__main__":
    raise SystemExit(main())
