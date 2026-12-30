#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BEHZAD_AI - Bulk Historical Daily Market Data Engine
Integrated with the existing BEHZAD_AI src.data.service.TsetmcProvider.

Safety:
- Creates a SQLite backup before ingestion.
- Does not drop or rewrite existing tables.
- Uses existing market_symbols/history_prices and/or
  instruments/market_observations tables.
- Does not fabricate intraday data or unavailable fields.
- Writes a resumable progress file and per-symbol error report.

Run from the project root:
  python BEHZAD_AI_HISTORICAL_BULK_ENGINE.py --start 1390-01-01 --end 1405-09-30

Dates are Jalali (YYYY-MM-DD). The source daily history is Gregorian and
is converted only for range filtering. Source date is preserved in raw_json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
import traceback
from datetime import datetime, timezone, date
from pathlib import Path
from contextlib import closing
from typing import Any

ENGINE_VERSION = "1.0.0"
SOURCE_ID = "tsetmc_cdn_unofficial"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), default=str)


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> date:
    """Convert Jalali date to Gregorian date without third-party packages."""
    jy += 1595
    days = -355668 + (365 * jy) + ((jy // 33) * 8) + (((jy % 33) + 3) // 4) + jd
    if jm <= 6:
        days += (jm - 1) * 31
    else:
        days += ((jm - 7) * 30) + 186

    gy = 400 * (days // 146097)
    days %= 146097

    if days > 36524:
        gy += 100 * ((days - 1) // 36524)
        days = (days - 1) % 36524
        if days >= 365:
            days += 1

    gy += 4 * (days // 1461)
    days %= 1461

    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365

    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0)
    month_days = [31, 29 if leap else 28, 31, 30, 31, 30,
                  31, 31, 30, 31, 30, 31]
    gm = 1
    while gm <= 12 and gd > month_days[gm - 1]:
        gd -= month_days[gm - 1]
        gm += 1
    return date(gy, gm, gd)


def parse_jalali(value: str) -> date:
    parts = value.strip().replace("/", "-").split("-")
    if len(parts) != 3:
        raise ValueError(f"Invalid Jalali date: {value}; expected YYYY-MM-DD")
    y, m, d = (int(x) for x in parts)
    if not (1300 <= y <= 1500 and 1 <= m <= 12 and 1 <= d <= 31):
        raise ValueError(f"Jalali date out of range: {value}")
    return jalali_to_gregorian(y, m, d)


def table_exists(conn: sqlite3.Connection, name: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,)
    ).fetchone() is not None


def columns(conn: sqlite3.Connection, table: str) -> set[str]:
    if not table_exists(conn, table):
        return set()
    return {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}


def backup_database(db_path: Path, backup_dir: Path) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    target = backup_dir / f"pre_historical_bulk_{stamp}.sqlite3"
    src = sqlite3.connect(str(db_path), timeout=60)
    dst = sqlite3.connect(str(target), timeout=60)
    try:
        src.backup(dst)
        check = dst.execute("PRAGMA integrity_check").fetchone()[0]
        if check != "ok":
            raise RuntimeError(f"Backup integrity check failed: {check}")
    finally:
        dst.close()
        src.close()
    return target


def unwrap_records(payload: Any) -> list[dict]:
    """Accept normalized provider output and common TSETMC response wrappers."""
    if payload is None:
        return []
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for key in (
            "daily_history", "closingPriceDaily", "closingPriceDailyList",
            "history", "records", "data", "items", "result"
        ):
            value = payload.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
        # Some providers return a single normalized record.
        date_keys = {"trade_date", "dEven", "date", "dateTime"}
        if any(k in payload for k in date_keys):
            return [payload]
    return []


def pick(row: dict, *keys):
    for key in keys:
        if key in row and row[key] is not None:
            return row[key]
    return None


def source_date_to_gregorian(row: dict) -> tuple[str | None, str | None]:
    raw = pick(row, "trade_date", "dEven", "date", "dateTime", "DEven")
    if raw is None:
        return None, None
    s = str(raw).strip()
    try:
        if len(s) == 8 and s.isdigit():
            dt = datetime.strptime(s, "%Y%m%d").date()
        else:
            dt = datetime.fromisoformat(s[:10].replace("/", "-")).date()
        return dt.isoformat(), s
    except Exception:
        return None, s


def normalize_daily(row: dict) -> dict:
    trade_date, source_date = source_date_to_gregorian(row)
    return {
        "trade_date": trade_date,
        "closing_price": pick(row, "closing_price", "pc", "pClosing", "closingPrice"),
        "last_price": pick(row, "last_price", "pl", "pDrCotVal", "lastPrice"),
        "min_price": pick(row, "min_price", "pmin", "pMin", "minPrice"),
        "max_price": pick(row, "max_price", "pmax", "pMax", "maxPrice"),
        "yesterday_price": pick(row, "yesterday_price", "py", "pYesterday", "yesterdayPrice"),
        "first_price": pick(row, "first_price", "pf", "pFirst", "firstPrice"),
        "trade_count": pick(row, "trade_count", "tno", "zTotTran", "tradeCount"),
        "volume": pick(row, "volume", "tvol", "qTotTran5J", "volumeTraded"),
        "total_value": pick(row, "total_value", "tval", "qTotCap", "totalValue"),
        "source_date": source_date,
        "raw_json": canonical(row),
    }


def save_legacy_history(conn: sqlite3.Connection, ins_code: str,
                        records: list[dict]) -> tuple[int, int]:
    cols = columns(conn, "history_prices")
    required = {
        "instrument_code", "trade_date", "closing_price", "last_price",
        "min_price", "max_price", "yesterday_price", "first_price",
        "trade_count", "q_tot_tran_5j", "total_value", "raw_json", "fetched_at"
    }
    if not required.issubset(cols):
        raise RuntimeError(
            "history_prices schema differs from the expected BEHZAD_AI contract; "
            f"missing={sorted(required - cols)}"
        )

    saved = duplicates = 0
    stamp = now_iso()
    for r in records:
        if not r["trade_date"]:
            continue
        cur = conn.execute("""
            INSERT INTO history_prices(
                instrument_code, trade_date, closing_price, last_price,
                min_price, max_price, yesterday_price, first_price,
                trade_count, q_tot_tran_5j, total_value, raw_json, fetched_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(instrument_code, trade_date) DO UPDATE SET
                closing_price=excluded.closing_price,
                last_price=excluded.last_price,
                min_price=excluded.min_price,
                max_price=excluded.max_price,
                yesterday_price=excluded.yesterday_price,
                first_price=excluded.first_price,
                trade_count=excluded.trade_count,
                q_tot_tran_5j=excluded.q_tot_tran_5j,
                total_value=excluded.total_value,
                raw_json=excluded.raw_json,
                fetched_at=excluded.fetched_at
        """, (
            ins_code, r["trade_date"], r["closing_price"], r["last_price"],
            r["min_price"], r["max_price"], r["yesterday_price"],
            r["first_price"], r["trade_count"], r["volume"],
            r["total_value"], r["raw_json"], stamp
        ))
        if cur.rowcount:
            saved += 1
        else:
            duplicates += 1
    return saved, duplicates


def save_observations(conn: sqlite3.Connection, ins_code: str,
                      records: list[dict]) -> tuple[int, int]:
    cols = columns(conn, "market_observations")
    required = {
        "observation_id", "instrument_id", "observation_type", "observed_at",
        "fetched_at", "source_id", "currency_unit", "payload_json", "payload_hash"
    }
    if not required.issubset(cols):
        raise RuntimeError(
            "market_observations schema differs from expected BEHZAD_AI contract; "
            f"missing={sorted(required - cols)}"
        )

    saved = duplicates = 0
    for row in records:
        payload = json.loads(row["raw_json"])
        payload_hash = sha256_text(row["raw_json"])
        cur = conn.execute("""
            INSERT OR IGNORE INTO market_observations(
                observation_id, instrument_id, observation_type, observed_at,
                fetched_at, source_id, currency_unit, payload_json, payload_hash
            ) VALUES(?,?,?,?,?,?,?,?,?)
        """, (
            sha256_text(ins_code + row["trade_date"] + payload_hash)[:32],
            ins_code, "daily_history", row["source_date"], now_iso(),
            SOURCE_ID, "IRR", row["raw_json"], payload_hash
        ))
        if cur.rowcount:
            saved += 1
        else:
            duplicates += 1
    return saved, duplicates


def read_symbols(conn: sqlite3.Connection) -> tuple[list[dict], str]:
    # Prefer the explicit common-stock classification when it exists.
    if table_exists(conn, "market_symbols"):
        c = columns(conn, "market_symbols")
        if {"instrument_code", "symbol"}.issubset(c):
            where = "WHERE instrument_code IS NOT NULL AND TRIM(instrument_code)<>''"
            if "is_common_stock" in c:
                count = conn.execute(
                    "SELECT COUNT(*) FROM market_symbols WHERE is_common_stock=1"
                ).fetchone()[0]
                if count:
                    where += " AND is_common_stock=1"
            select = ["instrument_code", "symbol"]
            for col in ("name", "category", "flow", "yval", "is_common_stock",
                        "classification_status"):
                if col in c:
                    select.append(col)
            rows = conn.execute(
                f"SELECT {','.join(select)} FROM market_symbols {where} "
                "ORDER BY symbol"
            ).fetchall()
            if rows:
                return [dict(x) for x in rows], "market_symbols"

    # Newer central registry used by src.data.service.DataService.
    if table_exists(conn, "instruments"):
        c = columns(conn, "instruments")
        if {"instrument_id", "symbol"}.issubset(c):
            select = ["instrument_id", "symbol"]
            for col in ("name", "market", "instrument_type", "status", "active"):
                if col in c:
                    select.append(col)
            rows = conn.execute(
                f"SELECT {','.join(select)} FROM instruments "
                "WHERE instrument_id IS NOT NULL AND TRIM(instrument_id)<>'' "
                "AND symbol IS NOT NULL AND TRIM(symbol)<>'' ORDER BY symbol"
            ).fetchall()
            if rows:
                return [
                    {"instrument_code": x["instrument_id"], **dict(x)}
                    for x in rows
                ], "instruments_unclassified"

    return [], "none"


def ensure_legacy_symbol(conn: sqlite3.Connection, symbol: dict) -> None:
    if not table_exists(conn, "market_symbols"):
        return
    c = columns(conn, "market_symbols")
    required = {"instrument_code", "symbol", "name", "updated_at"}
    if not required.issubset(c):
        return
    code = str(symbol.get("instrument_code") or symbol.get("instrument_id") or "")
    ticker = str(symbol.get("symbol") or "")
    name = str(symbol.get("name") or ticker)
    if not code or not ticker:
        return
    conn.execute("""
        INSERT OR IGNORE INTO market_symbols(
            instrument_code, symbol, name, yval, flow, category,
            is_common_stock, classification_status, updated_at
        ) VALUES(?,?,?,?,?,?,?,?,?)
    """, (
        code, ticker, name, symbol.get("yval"), symbol.get("flow"),
        symbol.get("category") or symbol.get("instrument_type"),
        symbol.get("is_common_stock"),
        symbol.get("classification_status") or "registry_classification_unverified",
        now_iso()
    ))


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str),
                    encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Bulk historical daily data ingestion for BEHZAD_AI"
    )
    ap.add_argument("--project", default="/storage/emulated/0/Download01/BEHZAD_AI")
    ap.add_argument("--db", default="", help="Exact SQLite path; default database/behzad_ai.sqlite3")
    ap.add_argument("--start", required=True, help="Jalali start date YYYY-MM-DD")
    ap.add_argument("--end", required=True, help="Jalali end date YYYY-MM-DD")
    ap.add_argument("--timeframe", default="DAILY",
                    choices=["DAILY"],
                    help="This release fetches and stores the real daily base series.")
    ap.add_argument("--delay", type=float, default=0.65)
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--limit-symbols", type=int, default=0,
                    help="0 means all symbols; use 3 for a small first test")
    ap.add_argument("--skip-market-refresh", action="store_true")
    args = ap.parse_args()

    project = Path(args.project).expanduser().resolve()
    if not project.is_dir():
        print(f"FATAL: project directory not found: {project}")
        return 2

    db_path = Path(args.db).expanduser().resolve() if args.db else (
        project / "database" / "behzad_ai.sqlite3"
    )
    if not db_path.is_file():
        print(f"FATAL: exact central database not found: {db_path}")
        print("No alternative database was selected automatically.")
        return 3

    try:
        start_g = parse_jalali(args.start)
        end_g = parse_jalali(args.end)
        if start_g > end_g:
            raise ValueError("--start must be earlier than --end")
    except Exception as exc:
        print(f"FATAL: invalid date range: {exc}")
        return 4

    stamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    report_dir = project / "PROJECT_CONTROL" / "HISTORICAL_DATA_ENGINE"
    report_dir.mkdir(parents=True, exist_ok=True)
    backup_dir = project / "database" / "backups"

    print("BEHZAD_AI HISTORICAL BULK ENGINE", ENGINE_VERSION)
    print("PROJECT:", project)
    print("DATABASE:", db_path)
    print("JALALI RANGE:", args.start, "to", args.end)
    print("GREGORIAN RANGE:", start_g.isoformat(), "to", end_g.isoformat())
    print("TIMEFRAME:", args.timeframe)

    try:
        backup_path = backup_database(db_path, backup_dir)
        print("DATABASE_BACKUP=PASS", backup_path)
    except Exception as exc:
        print("FATAL: database backup failed; ingestion was not started:", repr(exc))
        return 5

    # Load the project's existing provider; do not replace its data contracts.
    os.chdir(project)
    if str(project) not in sys.path:
        sys.path.insert(0, str(project))
    try:
        from src.data.service import DataService
        service = DataService()
        # Register the existing TSETMC source contract when the project's
        # source registry is available; this is additive and non-destructive.
        try:
            service.register_default_sources()
        except Exception as source_exc:
            print("SOURCE_REGISTRATION_WARNING:", repr(source_exc))
    except Exception as exc:
        print("FATAL: could not load existing BEHZAD_AI TSETMC provider.")
        print("Expected import: src.data.service.DataService")
        print("DETAIL:", repr(exc))
        print("No database schema or data was changed by this engine.")
        return 6

    try:
        with closing(sqlite3.connect(str(db_path), timeout=60)) as conn:
            conn.row_factory = sqlite3.Row
            symbols, registry = read_symbols(conn)

        if not symbols and not args.skip_market_refresh:
            print("SYMBOL_REGISTRY_EMPTY: trying existing DataService market-watch collector")
            try:
                refresh = service.collect_market_watch()
                print("MARKET_WATCH_RESULT:", canonical(refresh))
            except Exception as exc:
                print("MARKET_WATCH_FAILED:", repr(exc))

            with closing(sqlite3.connect(str(db_path), timeout=60)) as conn:
                conn.row_factory = sqlite3.Row
                symbols, registry = read_symbols(conn)

        if not symbols:
            print("FATAL: no verified instrument identifiers were found.")
            print("The engine will not guess ticker-to-InsCode mappings.")
            return 7

        # Validate source method before processing the entire market.
        if not callable(getattr(service.tsetmc, "daily_history", None)):
            print("FATAL: installed TsetmcProvider has no daily_history() method.")
            return 8

        if args.limit_symbols > 0:
            symbols = symbols[:args.limit_symbols]

        print(f"SYMBOL_REGISTRY={registry}")
        print(f"SYMBOLS_SELECTED={len(symbols)}")

        result = {
            "engine": "BEHZAD_AI_HISTORICAL_BULK_ENGINE",
            "version": ENGINE_VERSION,
            "started_at": now_iso(),
            "project": str(project),
            "database": str(db_path),
            "backup": str(backup_path),
            "source": SOURCE_ID,
            "registry": registry,
            "jalali_start": args.start,
            "jalali_end": args.end,
            "gregorian_start": start_g.isoformat(),
            "gregorian_end": end_g.isoformat(),
            "requested_timeframe": args.timeframe,
            "base_data_timeframe": "DAILY",
            "symbols_total": len(symbols),
            "symbols_succeeded": 0,
            "symbols_partial": 0,
            "symbols_failed": 0,
            "records_received": 0,
            "records_in_range": 0,
            "records_saved": 0,
            "duplicates": 0,
            "records_without_parseable_date": 0,
            "errors": [],
            "intraday_status": "AWAITING_REAL_INTRADAY_SOURCE",
            "notes": [
                "Daily records are fetched from the existing BEHZAD_AI TsetmcProvider.",
                "Weekly/monthly/quarterly/semiannual/yearly are derived from daily data; "
                "this engine stores the daily base series.",
                "Intraday bars are not synthesized from daily data."
            ]
        }

        progress_path = report_dir / "HISTORICAL_BULK_PROGRESS.json"
        error_path = report_dir / f"HISTORICAL_BULK_ERRORS_{stamp}.json"
        report_path = report_dir / f"HISTORICAL_BULK_REPORT_{stamp}.json"

        for index, sym in enumerate(symbols, 1):
            ins_code = str(sym.get("instrument_code") or sym.get("instrument_id") or "").strip()
            ticker = str(sym.get("symbol") or "").strip()
            if not ins_code.isdigit():
                result["symbols_failed"] += 1
                result["errors"].append({
                    "instrument_code": ins_code, "symbol": ticker,
                    "error": "invalid_or_missing_numeric_instrument_id"
                })
                continue

            try:
                payload = service.tsetmc.daily_history(ins_code, 0)
                raw_records = unwrap_records(payload)
                result["records_received"] += len(raw_records)

                normalized = []
                for raw in raw_records:
                    item = normalize_daily(raw)
                    if not item["trade_date"]:
                        result["records_without_parseable_date"] += 1
                        continue
                    d = date.fromisoformat(item["trade_date"])
                    if start_g <= d <= end_g:
                        normalized.append(item)

                result["records_in_range"] += len(normalized)
                if not normalized:
                    result["symbols_partial"] += 1
                    result["errors"].append({
                        "instrument_code": ins_code, "symbol": ticker,
                        "error": "no_daily_records_in_requested_range",
                        "source_records": len(raw_records)
                    })
                else:
                    with closing(sqlite3.connect(str(db_path), timeout=60)) as conn:
                        conn.execute("PRAGMA busy_timeout=60000")
                        conn.execute("PRAGMA foreign_keys=ON")
                        ensure_legacy_symbol(conn, sym)

                        saved_total = duplicate_total = 0
                        if table_exists(conn, "history_prices"):
                            s, d = save_legacy_history(conn, ins_code, normalized)
                            saved_total += s
                            duplicate_total += d

                        if table_exists(conn, "market_observations"):
                            s, d = save_observations(conn, ins_code, normalized)
                            saved_total += s
                            duplicate_total += d

                        if not table_exists(conn, "history_prices") and not table_exists(conn, "market_observations"):
                            raise RuntimeError(
                                "No supported historical storage table found "
                                "(history_prices or market_observations)."
                            )
                        conn.commit()

                    result["records_saved"] += saved_total
                    result["duplicates"] += duplicate_total
                    result["symbols_succeeded"] += 1

                print(
                    f"[{index}/{len(symbols)}] {ticker or ins_code}: "
                    f"source={len(raw_records)} in_range={len(normalized)} "
                    f"saved={saved_total if normalized else 0}"
                )

            except KeyboardInterrupt:
                print("INTERRUPTED_BY_USER: progress saved; rerun the same command to continue.")
                write_json(progress_path, result)
                write_json(error_path, result["errors"])
                return 130
            except Exception as exc:
                result["symbols_failed"] += 1
                result["errors"].append({
                    "instrument_code": ins_code,
                    "symbol": ticker,
                    "error": repr(exc),
                    "traceback": traceback.format_exc(limit=3)
                })
                print(f"[{index}/{len(symbols)}] {ticker or ins_code}: FAILED {exc}")

            result["updated_at"] = now_iso()
            write_json(progress_path, result)
            time.sleep(max(0.1, args.delay))

        result["finished_at"] = now_iso()
        result["status"] = (
            "COMPLETED" if result["symbols_failed"] == 0
            and result["symbols_partial"] == 0 else "COMPLETED_WITH_GAPS"
        )
        write_json(report_path, result)
        write_json(error_path, result["errors"])
        write_json(progress_path, result)

        print("\n========== FINAL RESULT ==========")
        print("STATUS:", result["status"])
        print("SYMBOLS_TOTAL:", result["symbols_total"])
        print("SYMBOLS_SUCCEEDED:", result["symbols_succeeded"])
        print("SYMBOLS_PARTIAL:", result["symbols_partial"])
        print("SYMBOLS_FAILED:", result["symbols_failed"])
        print("RECORDS_RECEIVED:", result["records_received"])
        print("RECORDS_IN_RANGE:", result["records_in_range"])
        print("RECORDS_SAVED:", result["records_saved"])
        print("DUPLICATES:", result["duplicates"])
        print("BACKUP:", backup_path)
        print("REPORT:", report_path)
        print("ERRORS:", error_path)
        print("PROGRESS:", progress_path)
        return 0 if result["symbols_failed"] == 0 else 10

    except Exception as exc:
        print("FATAL:", repr(exc))
        traceback.print_exc()
        return 11


if __name__ == "__main__":
    raise SystemExit(main())
