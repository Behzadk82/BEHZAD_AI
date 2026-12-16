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



HISTORY_FETCH_PROFILE = "tsetmc_daily_top_0_v1"


def select_history_candidates(db: Database, fetch_profile: str = HISTORY_FETCH_PROFILE) -> list[str]:
    """Select instruments lacking a completed checkpoint backed by persisted history.

    A stale completed checkpoint must not suppress a retry when its market
    history rows are absent or the stored completion counters are invalid.
    """
    with db.connect() as conn:
        has_state = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_history_ingestion_state'"
        ).fetchone() is not None
        has_history = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_history_records'"
        ).fetchone() is not None
        if not has_state or not has_history:
            rows = conn.execute(
                "SELECT instrument_id FROM instruments WHERE source_id=? ORDER BY instrument_id",
                (TsetmcProvider.SOURCE_ID,),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT i.instrument_id FROM instruments i
                   LEFT JOIN market_history_ingestion_state s
                     ON s.instrument_id=i.instrument_id AND s.source_id=?
                    AND s.fetch_profile=? AND s.status='completed'
                    AND s.records_received>0 AND s.records_rejected=0
                    AND EXISTS (
                      SELECT 1 FROM market_history_records h
                      WHERE h.instrument_id=i.instrument_id
                        AND h.source_id=s.source_id
                    )
                   WHERE s.instrument_id IS NULL AND i.source_id=? ORDER BY i.instrument_id""",
                (TsetmcProvider.SOURCE_ID, fetch_profile, TsetmcProvider.SOURCE_ID),
            ).fetchall()
    return [str(row["instrument_id"]) for row in rows]


def start_history_checkpoint(db: Database, instrument_id: str,
                             fetch_profile: str = HISTORY_FETCH_PROFILE) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with db.connect() as conn, conn:
        conn.execute(
            """INSERT INTO market_history_ingestion_state
               (instrument_id,source_id,fetch_profile,status,attempt_count,
                started_at,last_attempt_at,updated_at)
               VALUES(?,?,?,'in_progress',1,?,?,?)
               ON CONFLICT(instrument_id,source_id,fetch_profile) DO UPDATE SET
                 status='in_progress',
                 attempt_count=market_history_ingestion_state.attempt_count+1,
                 started_at=COALESCE(market_history_ingestion_state.started_at,excluded.started_at),
                 last_attempt_at=excluded.last_attempt_at,completed_at=NULL,last_error=NULL,
                 updated_at=excluded.updated_at""",
            (str(instrument_id), TsetmcProvider.SOURCE_ID, fetch_profile, now, now, now),
        )


def finish_history_checkpoint(db: Database, instrument_id: str, *, status: str,
                              records_received: int = 0, records_inserted: int = 0,
                              records_duplicates: int = 0, records_rejected: int = 0,
                              source_dates: list[str] | None = None,
                              error: str | None = None,
                              fetch_profile: str = HISTORY_FETCH_PROFILE) -> None:
    if status not in {"completed", "partial", "empty", "failed"}:
        raise ValueError("Invalid history checkpoint status")
    dates = sorted(v for v in (source_dates or []) if len(str(v)) == 8 and str(v).isdigit())
    now = datetime.now(timezone.utc).isoformat()
    with db.connect() as conn, conn:
        conn.execute(
            """UPDATE market_history_ingestion_state
               SET status=?,records_received=?,records_inserted=?,records_duplicates=?,
                   records_rejected=?,source_date_min=?,source_date_max=?,completed_at=?,
                   last_error=?,updated_at=?
               WHERE instrument_id=? AND source_id=? AND fetch_profile=?""",
            (status, int(records_received), int(records_inserted), int(records_duplicates),
             int(records_rejected), dates[0] if dates else None, dates[-1] if dates else None,
             now if status == "completed" else None, error, now, str(instrument_id),
             TsetmcProvider.SOURCE_ID, fetch_profile),
        )


def history_checkpoint_coverage(db: Database, fetch_profile: str = HISTORY_FETCH_PROFILE) -> dict:
    with db.connect() as conn:
        total = int(conn.execute(
            "SELECT COUNT(*) FROM instruments WHERE source_id=?",
            (TsetmcProvider.SOURCE_ID,),
        ).fetchone()[0])
        has_state = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_history_ingestion_state'"
        ).fetchone() is not None
        if not has_state:
            completed, counts = 0, {}
        else:
            completed = int(conn.execute(
                """SELECT COUNT(*) FROM market_history_ingestion_state s
                   JOIN instruments i ON i.instrument_id=s.instrument_id
                   WHERE s.source_id=? AND i.source_id=? AND s.fetch_profile=?
                     AND s.status='completed' AND s.records_received>0
                     AND s.records_rejected=0
                     AND EXISTS (
                       SELECT 1 FROM market_history_records h
                       WHERE h.instrument_id=s.instrument_id AND h.source_id=s.source_id
                     )""",
                (TsetmcProvider.SOURCE_ID, TsetmcProvider.SOURCE_ID, fetch_profile),
            ).fetchone()[0])
            rows = conn.execute(
                """SELECT s.status,COUNT(*) AS n FROM market_history_ingestion_state s
                   JOIN instruments i ON i.instrument_id=s.instrument_id
                   WHERE s.source_id=? AND i.source_id=? AND s.fetch_profile=?
                   GROUP BY s.status""",
                (TsetmcProvider.SOURCE_ID, TsetmcProvider.SOURCE_ID, fetch_profile),
            ).fetchall()
            counts = {row["status"]: int(row["n"]) for row in rows}
    return {"fetch_profile": fetch_profile, "total_instruments": total,
            "completed_instruments": completed, "pending_instruments": max(0,total-completed),
            "completion_pct": round(completed/total*100,4) if total else 0.0,
            "status_counts": counts}


def collect_history_coverage(db: Database, target_instrument_count: int | None = None) -> dict:
    """Return TSETMC-only history coverage; never mix provider populations."""
    source_id = TsetmcProvider.SOURCE_ID
    with db.connect() as conn:
        has_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_history_records'"
        ).fetchone() is not None
        total_source_instruments = int(conn.execute(
            "SELECT COUNT(*) FROM instruments WHERE source_id=?", (source_id,)
        ).fetchone()[0])
        denominator = int(target_instrument_count if target_instrument_count is not None
                          else total_source_instruments)
        if not has_table:
            return {
                "table_available": False,
                "source_id": source_id,
                "target_instruments": denominator,
                "instruments_with_history": 0,
                "instruments_without_history": denominator,
                "instrument_coverage_pct": 0.0,
                "records": 0,
                "duplicate_instrument_date_groups": 0,
                "invalid_source_date_rows": 0,
                "quality_status_counts": {},
                "unknown_unit_rows": 0,
                "unknown_adjustment_rows": 0,
                "incomplete_quality_rows": 0,
                "trading_calendar_gap_analysis": "AWAITING_VERIFIED_CALENDAR",
                "calendar_or_timezone_inferred": False,
            }
        scope = (source_id, source_id)
        records = int(conn.execute(
            "SELECT COUNT(*) FROM market_history_records h JOIN instruments i "
            "ON i.instrument_id=h.instrument_id WHERE h.source_id=? AND i.source_id=?",
            scope,
        ).fetchone()[0])
        covered = int(conn.execute(
            "SELECT COUNT(DISTINCT h.instrument_id) FROM market_history_records h "
            "JOIN instruments i ON i.instrument_id=h.instrument_id "
            "WHERE h.source_id=? AND i.source_id=?", scope,
        ).fetchone()[0])
        without_history = int(conn.execute(
            "SELECT COUNT(*) FROM instruments i WHERE i.source_id=? AND NOT EXISTS "
            "(SELECT 1 FROM market_history_records h WHERE h.instrument_id=i.instrument_id "
            "AND h.source_id=?)", (source_id, source_id),
        ).fetchone()[0])
        duplicate_groups = int(conn.execute(
            "SELECT COUNT(*) FROM (SELECT h.instrument_id,h.source_id,h.source_date_raw "
            "FROM market_history_records h JOIN instruments i ON i.instrument_id=h.instrument_id "
            "WHERE h.source_id=? AND i.source_id=? AND h.source_date_raw IS NOT NULL "
            "GROUP BY h.instrument_id,h.source_id,h.source_date_raw HAVING COUNT(*)>1)",
            scope,
        ).fetchone()[0])
        invalid_dates = int(conn.execute(
            "SELECT COUNT(*) FROM market_history_records h JOIN instruments i "
            "ON i.instrument_id=h.instrument_id WHERE h.source_id=? AND i.source_id=? "
            "AND (h.source_date_raw IS NULL OR length(h.source_date_raw)!=8 "
            "OR h.source_date_raw GLOB '*[^0-9]*')", scope,
        ).fetchone()[0])
        unknown_units = int(conn.execute(
            "SELECT COUNT(*) FROM market_history_records h JOIN instruments i "
            "ON i.instrument_id=h.instrument_id WHERE h.source_id=? AND i.source_id=? "
            "AND (h.price_unit IS NULL OR h.volume_unit IS NULL OR h.currency IS NULL)",
            scope,
        ).fetchone()[0])
        unknown_adjustments = int(conn.execute(
            "SELECT COUNT(*) FROM market_history_records h JOIN instruments i "
            "ON i.instrument_id=h.instrument_id WHERE h.source_id=? AND i.source_id=? "
            "AND (h.adjustment_status IS NULL OR lower(trim(h.adjustment_status)) IN ('', 'unknown'))",
            scope,
        ).fetchone()[0])
        incomplete_quality_rows = int(conn.execute(
            "SELECT COUNT(*) FROM market_history_records h JOIN instruments i "
            "ON i.instrument_id=h.instrument_id WHERE h.source_id=? AND i.source_id=? "
            "AND (h.quality_status IS NULL OR h.quality_status!='valid')",
            scope,
        ).fetchone()[0])
        quality_rows = conn.execute(
            "SELECT h.quality_status,COUNT(*) AS n FROM market_history_records h "
            "JOIN instruments i ON i.instrument_id=h.instrument_id "
            "WHERE h.source_id=? AND i.source_id=? GROUP BY h.quality_status", scope,
        ).fetchall()
        date_range = conn.execute(
            "SELECT MIN(h.source_date_raw),MAX(h.source_date_raw) "
            "FROM market_history_records h JOIN instruments i ON i.instrument_id=h.instrument_id "
            "WHERE h.source_id=? AND i.source_id=? AND h.source_date_raw IS NOT NULL", scope,
        ).fetchone()
    return {
        "table_available": True,
        "source_id": source_id,
        "target_instruments": denominator,
        "instruments_with_history": covered,
        "instruments_without_history": without_history,
        "instrument_coverage_pct": round((covered / denominator) * 100, 4) if denominator else 0.0,
        "records": records,
        "duplicate_instrument_date_groups": duplicate_groups,
        "invalid_source_date_rows": invalid_dates,
        "quality_status_counts": {row["quality_status"]: int(row["n"]) for row in quality_rows},
        "unknown_unit_rows": unknown_units,
        "unknown_adjustment_rows": unknown_adjustments,
        "incomplete_quality_rows": incomplete_quality_rows,
        "source_date_raw_min": date_range[0],
        "source_date_raw_max": date_range[1],
        "trading_calendar_gap_analysis": "AWAITING_VERIFIED_CALENDAR",
        "calendar_or_timezone_inferred": False,
    }

def history_ingestion_acceptance(health_ok: bool, foreign_key_violations: int,
                                history: dict, checkpoint_coverage: dict,
                                instrument_count: int, history_coverage: dict) -> bool:
    """Accept only when every TSETMC instrument has a completed checkpoint.

    A limited run may be successful as an execution, but it is never global
    history acceptance unless previously completed checkpoints cover the
    entire source population. This prevents a small sample from being
    reported as complete market history.
    """
    eligible = int(history.get("eligible", 0))
    attempted = int(history.get("attempted", 0))
    completed_this_run = int(history.get("completed_instruments", 0))
    checkpoint_completed = int(checkpoint_coverage.get("completed_instruments", 0))
    checkpoint_pending = int(checkpoint_coverage.get(
        "pending_instruments", max(0, instrument_count - checkpoint_completed)
    ))
    return bool(
        health_ok
        and int(foreign_key_violations) == 0
        and attempted == eligible
        and completed_this_run == eligible
        and not history.get("errors")
        and int(history.get("rejected", 0)) == 0
        and int(history.get("incomplete", 0)) == 0
        and int(instrument_count) > 0
        and int(checkpoint_coverage.get("total_instruments", -1)) == int(instrument_count)
        and checkpoint_completed == int(instrument_count)
        and checkpoint_pending == 0
        and int(history_coverage.get("target_instruments", -1)) == int(instrument_count)
        and int(history_coverage.get("instruments_with_history", 0)) == int(instrument_count)
        and int(history_coverage.get("instruments_without_history", instrument_count)) == 0
        and int(history_coverage.get("records", 0))
            >= int(history_coverage.get("instruments_with_history", 0))
        and int(history_coverage.get("invalid_source_date_rows", 0)) == 0
        and int(history_coverage.get("duplicate_instrument_date_groups", 0)) == 0
    )


def history_data_quality_acceptance(history_coverage: dict) -> bool:
    """Full DB-05 acceptance also requires verified units, adjustments and calendar."""
    return bool(
        history_coverage.get("table_available")
        and int(history_coverage.get("unknown_unit_rows", 0)) == 0
        and int(history_coverage.get("unknown_adjustment_rows", 0)) == 0
        and int(history_coverage.get("incomplete_quality_rows", 0)) == 0
        and str(history_coverage.get("trading_calendar_gap_analysis", "")).startswith("VERIFIED_")
    )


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
    fetch_profile = f"tsetmc_daily_top_{args.history_top}_v1"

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
        "history_fetch_profile": fetch_profile,
        "backup_path": None,
        "migrations_applied": [],
        "identity_reconciliation": None,
        "history": {"eligible": 0, "attempted": 0, "inserted": 0, "duplicates": 0,
                    "rejected": 0, "incomplete": 0, "empty_responses": 0, "retry_attempts": 0,
                    "completed_instruments": 0, "errors": []},
        "database_health": None,
    }

    with db.connect() as conn:
        instrument_count = conn.execute(
            "SELECT COUNT(*) FROM instruments WHERE source_id=?",
            (TsetmcProvider.SOURCE_ID,),
        ).fetchone()[0]
        history_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_history_records'"
        ).fetchone() is not None
        existing_history = conn.execute(
            "SELECT COUNT(DISTINCT h.instrument_id) FROM market_history_records h "
            "JOIN instruments i ON i.instrument_id=h.instrument_id WHERE h.source_id=? AND i.source_id=?",
            (TsetmcProvider.SOURCE_ID, TsetmcProvider.SOURCE_ID),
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
        report["history"]["eligible"] = len(select_history_candidates(db, fetch_profile))
        report["history_coverage"] = collect_history_coverage(db, instrument_count)
        report["history_checkpoint_coverage"] = history_checkpoint_coverage(db, fetch_profile)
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
            candidates = select_history_candidates(db, fetch_profile)
        if args.max_symbols:
            candidates = candidates[:args.max_symbols]
        report["history"]["eligible"] = len(candidates)
        provider = service.tsetmc

        for index, instrument_id in enumerate(candidates, start=1):
            report["history"]["attempted"] += 1
            last_error = None
            completed = False
            for attempt in range(1, args.retry_attempts + 1):
                start_history_checkpoint(db, instrument_id, fetch_profile)
                try:
                    payload = provider.daily_history(instrument_id, args.history_top)
                    bars = [] if payload is None else (payload if isinstance(payload, list) else [payload])
                    if not bars:
                        last_error = {"status": "empty_source_response"}
                        report["history"]["empty_responses"] += 1
                        finish_history_checkpoint(db, instrument_id, fetch_profile=fetch_profile, status="empty",
                                                  error=json.dumps(last_error))
                    else:
                        source_dates = [
                            str(item.get("dEven", item.get("date", item.get("dateValue", "")))).strip()
                            if isinstance(item, dict) else ""
                            for item in bars
                        ]
                        valid_dates = [v for v in source_dates if len(v) == 8 and v.isdigit()]
                        result = service._persist_daily_history_records(instrument_id, bars)
                        for key in ("inserted", "duplicates", "rejected", "incomplete"):
                            report["history"][key] += int(result.get(key, 0))
                        if (int(result.get("rejected", 0)) == 0
                                and int(result.get("incomplete", 0)) == 0
                                and len(valid_dates) == len(bars)):
                            completed = True
                            report["history"]["completed_instruments"] += 1
                            last_error = None
                            finish_history_checkpoint(
                                db, instrument_id, fetch_profile=fetch_profile,
                                status="completed", records_received=len(bars),
                                records_inserted=int(result.get("inserted", 0)),
                                records_duplicates=int(result.get("duplicates", 0)),
                                records_rejected=int(result.get("rejected", 0)),
                                source_dates=valid_dates)
                            break
                        last_error = {"status": "source_rows_rejected_or_invalid_date",
                                      "rejected": int(result.get("rejected", 0)),
                                      "incomplete": int(result.get("incomplete", 0)),
                                      "invalid_date_rows": len(bars)-len(valid_dates)}
                        finish_history_checkpoint(
                            db, instrument_id, fetch_profile=fetch_profile,
                            status="partial", records_received=len(bars),
                            records_inserted=int(result.get("inserted", 0)),
                            records_duplicates=int(result.get("duplicates", 0)),
                            records_rejected=int(result.get("rejected", 0)),
                            source_dates=valid_dates,
                            error=json.dumps(last_error, ensure_ascii=False))
                    if attempt < args.retry_attempts:
                        report["history"]["retry_attempts"] += 1
                        time.sleep(args.retry_backoff_seconds * (2 ** (attempt - 1)))
                except Exception as exc:
                    last_error = {"error_type": type(exc).__name__, "error": str(exc)}
                    finish_history_checkpoint(db, instrument_id, fetch_profile=fetch_profile,
                                              status="failed",
                                              error=json.dumps(last_error, ensure_ascii=False))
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
        report["history_checkpoint_coverage"] = history_checkpoint_coverage(db, fetch_profile)
        ingestion_ok = history_ingestion_acceptance(
            health_ok=bool(health.get("ok")),
            foreign_key_violations=len(fk_violations),
            history=report["history"],
            checkpoint_coverage=report["history_checkpoint_coverage"],
            instrument_count=instrument_count,
            history_coverage=report["history_coverage"],
        )
        quality_ok = history_data_quality_acceptance(report["history_coverage"])
        report["ingestion_acceptance"] = "PASS" if ingestion_ok else "PARTIAL"
        report["data_quality_acceptance"] = "PASS" if quality_ok else "AWAITING_SOURCE"
        report["data_quality_blockers"] = []
        if not report["history_coverage"].get("table_available"):
            report["data_quality_blockers"].append("MARKET_HISTORY_TABLE_UNAVAILABLE")
        if int(report["history_coverage"].get("unknown_unit_rows", 0)):
            report["data_quality_blockers"].append("PRICE_VOLUME_CURRENCY_UNITS_UNVERIFIED")
        if int(report["history_coverage"].get("unknown_adjustment_rows", 0)):
            report["data_quality_blockers"].append("PRICE_ADJUSTMENT_STATUS_UNVERIFIED")
        if int(report["history_coverage"].get("incomplete_quality_rows", 0)):
            report["data_quality_blockers"].append("INCOMPLETE_HISTORY_RECORDS_PRESENT")
        if not str(report["history_coverage"].get("trading_calendar_gap_analysis", "")).startswith("VERIFIED_"):
            report["data_quality_blockers"].append("TRADING_CALENDAR_NOT_VERIFIED")
        report["acceptance"] = (
            "PASS_DB05_FULL_ACCEPTANCE" if ingestion_ok and quality_ok
            else "AWAITING_SOURCE_DATA_QUALITY" if ingestion_ok
            else "PARTIAL_REQUIRES_REMEDIATION"
        )

    temporary = report_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    temporary.replace(report_path)
    print(json.dumps({**report, "report_path": str(report_path)}, ensure_ascii=False, indent=2))
    return 0 if not args.apply or report.get("ingestion_acceptance") == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
