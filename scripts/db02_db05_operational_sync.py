#!/usr/bin/env python3
"""Single controlled Termux entry point for DB-02 identity and DB-05 history.

Dry-run is the default. Applying changes requires --apply. The script creates
an SQLite backup before migrations, applies the repository migration chain,
reconciles only TSETMC-backed identities, then fetches missing daily-history
records without inferring calendar, timezone, price units, or volume units.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
import sys

# Running a file from scripts/ puts scripts/, not the repository root, on
# sys.path. Add the project root so package imports work in Termux and CI.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.core.config import load_settings
from src.core.database import Database
from src.core.instrument_identity import InstrumentIdentityService
from src.data.providers import TsetmcProvider
from src.data.service import DataService


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def collect_history_coverage(db: Database, target_instrument_count: int | None = None) -> dict:
    """Return daily-history coverage without inventing a trading calendar."""
    with db.connect() as conn:
        has_table = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_history_records'").fetchone() is not None
        total = conn.execute("SELECT COUNT(*) FROM instruments").fetchone()[0]
        if not has_table:
            denominator = int(target_instrument_count if target_instrument_count is not None else total)
            return {"table_available": False, "target_instruments": denominator, "instruments_with_history": 0, "instruments_without_history": total, "instrument_coverage_pct": 0.0, "records": 0, "duplicate_instrument_date_groups": 0, "invalid_source_date_rows": 0, "quality_status_counts": {}, "unknown_unit_rows": 0, "trading_calendar_gap_analysis": "AWAITING_VERIFIED_CALENDAR", "calendar_or_timezone_inferred": False}
        records = conn.execute("SELECT COUNT(*) FROM market_history_records").fetchone()[0]
        covered = conn.execute("SELECT COUNT(DISTINCT instrument_id) FROM market_history_records").fetchone()[0]
        without_history = conn.execute("SELECT COUNT(*) FROM instruments i WHERE NOT EXISTS (SELECT 1 FROM market_history_records h WHERE h.instrument_id=i.instrument_id)").fetchone()[0]
        duplicate_groups = conn.execute("SELECT COUNT(*) FROM (SELECT instrument_id, source_id, source_date_raw FROM market_history_records WHERE source_date_raw IS NOT NULL GROUP BY instrument_id, source_id, source_date_raw HAVING COUNT(*) > 1)").fetchone()[0]
        invalid_dates = conn.execute("SELECT COUNT(*) FROM market_history_records WHERE source_date_raw IS NULL OR length(source_date_raw) != 8 OR source_date_raw GLOB '*[^0-9]*'").fetchone()[0]
        unknown_units = conn.execute("SELECT COUNT(*) FROM market_history_records WHERE price_unit IS NULL OR volume_unit IS NULL OR currency IS NULL").fetchone()[0]
        quality_rows = conn.execute("SELECT quality_status, COUNT(*) AS n FROM market_history_records GROUP BY quality_status").fetchall()
        date_range = conn.execute("SELECT MIN(source_date_raw), MAX(source_date_raw) FROM market_history_records WHERE source_date_raw IS NOT NULL").fetchone()
    denominator = int(target_instrument_count if target_instrument_count is not None else total)
    return {
        "table_available": True,
        "target_instruments": denominator,
        "instruments_with_history": int(covered),
        "instruments_without_history": int(without_history),
        "instrument_coverage_pct": round((covered / denominator) * 100, 4) if denominator else 0.0,
        "records": int(records),
        "duplicate_instrument_date_groups": int(duplicate_groups),
        "invalid_source_date_rows": int(invalid_dates),
        "quality_status_counts": {row["quality_status"]: int(row["n"]) for row in quality_rows},
        "unknown_unit_rows": int(unknown_units),
        "source_date_raw_min": date_range[0],
        "source_date_raw_max": date_range[1],
        "trading_calendar_gap_analysis": "AWAITING_VERIFIED_CALENDAR",
        "calendar_or_timezone_inferred": False,
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=None)
    parser.add_argument("--database", type=Path, default=None)
    parser.add_argument("--apply", action="store_true", help="Back up and apply migrations, identity reconciliation, and history ingestion.")
    parser.add_argument("--max-symbols", type=int, default=0, help="Maximum missing-history instruments; 0 means all.")
    parser.add_argument("--delay-seconds", type=float, default=0.25, help="Delay between TSETMC history requests.")
    parser.add_argument("--history-top", type=int, default=0, help="TSETMC daily-history endpoint top parameter (0 requests provider default/full available history).")
    parser.add_argument("--retry-attempts", type=int, default=3, help="Attempts per instrument for transient errors or empty responses.")
    parser.add_argument("--retry-backoff-seconds", type=float, default=2.0, help="Exponential retry base delay.")
    args = parser.parse_args()

    if args.max_symbols < 0 or args.delay_seconds < 0 or args.history_top < 0 or args.retry_attempts < 1 or args.retry_backoff_seconds < 0:
        parser.error("--max-symbols, --delay-seconds and --history-top cannot be negative.")

    settings = load_settings(args.project_root)
    project_root = settings.project_root
    database_path = (args.database or settings.database_path).expanduser().resolve()
    if not database_path.is_file():
        parser.error(f"Existing central SQLite database not found: {database_path}")

    backup_dir = project_root / "PROJECT_CONTROL" / "backups" / f"DB02_DB05_OPERATIONAL_SYNC_{utc_stamp()}"
    report_dir = project_root / "PROJECT_CONTROL" / "DB_AUDITS"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"DB02_DB05_OPERATIONAL_SYNC_{utc_stamp()}.json"

    db = Database(database_path, settings.busy_timeout_ms)
    service = DataService(db=db)
    if args.apply and not callable(getattr(service, "_persist_daily_history_records", None)):
        parser.error(
            "Local DataService is missing _persist_daily_history_records; "
            "sync src/data/service.py from origin/main before applying. "
            "No backup, migration, or database write has been performed by this preflight."
        )
    report = {
        "package": "DB-02+DB-05_OPERATIONAL_SYNC",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "database": str(database_path),
        "mode": "apply" if args.apply else "dry_run",
        "synthetic_data_used": False,
        "calendar_or_timezone_inferred": False,
        "unit_inference_performed": False,
        "backup_path": None,
        "migrations_applied": [],
        "identity_reconciliation": None,
        "history": {"eligible": 0, "attempted": 0, "inserted": 0, "duplicates": 0,
                    "rejected": 0, "empty_responses": 0, "retry_attempts": 0,
                    "completed_instruments": 0, "errors": []},
        "database_health": None,
    }

    with db.connect() as conn:
        instrument_count = conn.execute("SELECT COUNT(*) FROM instruments").fetchone()[0]
        history_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_history_records'"
        ).fetchone() is not None
        existing_history = conn.execute(
            "SELECT COUNT(DISTINCT instrument_id) FROM market_history_records"
        ).fetchone()[0] if history_table else 0
    report["instrument_count_before"] = instrument_count
    report["history_table_existed_before"] = history_table
    report["instruments_with_history_before"] = existing_history

    if not args.apply:
        report["planned_actions"] = [
            "Create SQLite backup",
            "Apply pending schema migrations",
            "Register configured default sources",
            "Reconcile TSETMC-backed instrument identities only",
            "Fetch and persist missing daily-history records",
            "Run SQLite integrity and foreign-key checks",
        ]
        report["history"]["eligible"] = max(0, instrument_count - existing_history)
        report["history_coverage"] = collect_history_coverage(db, instrument_count)
    else:
        backup_path = db.backup(backup_dir)
        report["backup_path"] = str(backup_path)

        # Verify the physical SQLite backup before the first schema/data write.
        if not backup_path.is_file() or backup_path.stat().st_size <= 0:
            raise RuntimeError("SQLite backup is missing or empty; database was not modified.")
        backup_conn = sqlite3.connect(str(backup_path))
        try:
            backup_integrity = backup_conn.execute("PRAGMA integrity_check").fetchone()[0]
            backup_fk_violations = backup_conn.execute("PRAGMA foreign_key_check").fetchall()
            backup_tables = backup_conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table'"
            ).fetchone()[0]
        finally:
            backup_conn.close()
        if backup_integrity != "ok" or backup_fk_violations:
            raise RuntimeError(
                "SQLite backup verification failed; database was not modified "
                f"(integrity={backup_integrity}, foreign_key_violations={len(backup_fk_violations)})."
            )
        backup_hash = hashlib.sha256()
        with backup_path.open("rb") as backup_file:
            for chunk in iter(lambda: backup_file.read(1024 * 1024), b""):
                backup_hash.update(chunk)
        report["backup_verification"] = {
            "status": "PASS",
            "size_bytes": backup_path.stat().st_size,
            "sha256": backup_hash.hexdigest(),
            "integrity_check": backup_integrity,
            "foreign_key_violations": len(backup_fk_violations),
            "table_count": backup_tables,
        }

        report["migrations_applied"] = db.initialize(project_root / "database" / "schema")
        service.register_default_sources()

        identity = InstrumentIdentityService(database_path)
        report["identity_reconciliation"] = identity.reconcile_from_instruments(
            apply=True,
            backup_dir=backup_dir / "identity_reconciliation",
            tsetmc_source_ids=("tsetmc_cdn_unofficial",),
        )

        with db.connect() as conn:
            rows = conn.execute(
                """SELECT i.instrument_id
                   FROM instruments i
                   LEFT JOIN market_history_records h
                     ON h.instrument_id = i.instrument_id
                   GROUP BY i.instrument_id
                   HAVING COUNT(h.history_id) = 0
                   ORDER BY i.instrument_id"""
            ).fetchall()
        candidates = [str(row["instrument_id"]) for row in rows]
        if args.max_symbols:
            candidates = candidates[:args.max_symbols]
        report["history"]["eligible"] = len(rows)
        provider = service.tsetmc

        for index, instrument_id in enumerate(candidates, start=1):
            report["history"]["attempted"] += 1
            last_error = None
            completed = False
            for attempt in range(1, args.retry_attempts + 1):
                try:
                    payload = provider.daily_history(instrument_id, args.history_top)
                    bars = payload if isinstance(payload, list) else [payload]
                    bars = [item for item in bars if isinstance(item, dict)]
                    if not bars:
                        last_error = {"status": "empty_source_response"}
                        report["history"]["empty_responses"] += 1
                    else:
                        result = service._persist_daily_history_records(instrument_id, bars)
                        for key in ("inserted", "duplicates", "rejected"):
                            report["history"][key] += int(result.get(key, 0))
                        if int(result.get("rejected", 0)) == 0:
                            completed = True
                            report["history"]["completed_instruments"] += 1
                            last_error = None
                            break
                        last_error = {
                            "status": "source_rows_rejected",
                            "rejected": int(result.get("rejected", 0)),
                        }
                    if attempt < args.retry_attempts:
                        report["history"]["retry_attempts"] += 1
                        time.sleep(args.retry_backoff_seconds * (2 ** (attempt - 1)))
                except Exception as exc:
                    last_error = {
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                    }
                    if attempt < args.retry_attempts:
                        report["history"]["retry_attempts"] += 1
                        time.sleep(args.retry_backoff_seconds * (2 ** (attempt - 1)))
            if not completed:
                report["history"]["errors"].append({
                    "instrument_id": instrument_id,
                    **(last_error or {"status": "not_completed"}),
                })
            if index % 25 == 0 or index == len(candidates):
                print(
                    json.dumps({
                        "progress": index,
                        "total": len(candidates),
                        "completed_instruments": report["history"]["completed_instruments"],
                        "inserted_records": report["history"]["inserted"],
                        "errors": len(report["history"]["errors"]),
                    }, ensure_ascii=False),
                    flush=True,
                )
            if args.delay_seconds and index < len(candidates):
                time.sleep(args.delay_seconds)

        health = db.health_check()
        with db.connect() as conn:
            fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
            history_rows = conn.execute("SELECT COUNT(*) FROM market_history_records").fetchone()[0]
            history_instruments = conn.execute(
                "SELECT COUNT(DISTINCT instrument_id) FROM market_history_records"
            ).fetchone()[0]
        report["database_health"] = {
            **health,
            "foreign_key_violations": len(fk_violations),
            "market_history_records": history_rows,
            "instruments_with_history": history_instruments,
        }
        report["history_coverage"] = collect_history_coverage(db, instrument_count)
        report["acceptance"] = (
            "PASS_CODE_AND_LOCAL_DB_CHECKS"
            if health.get("ok")
            and not fk_violations
            and report["history"]["attempted"] == report["history"]["eligible"]
            and report["history"]["completed_instruments"] == report["history"]["eligible"]
            and not report["history"]["errors"]
            and report["history"]["rejected"] == 0
            else "PARTIAL_REQUIRES_REMEDIATION"
        )

    temporary = report_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    temporary.replace(report_path)
    print(json.dumps({**report, "report_path": str(report_path)}, ensure_ascii=False, indent=2))
    return 0 if not args.apply or report.get("acceptance") == "PASS_CODE_AND_LOCAL_DB_CHECKS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
