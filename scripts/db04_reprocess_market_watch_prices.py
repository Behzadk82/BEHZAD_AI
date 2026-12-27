#!/usr/bin/env python3
"""Safely re-normalize legacy TSETMC market-watch price extremes.

Dry-run is the default. --apply creates a SQLite backup, updates only the
normalized projection from source-native pmx/pmn, preserves raw_json and
content_hash, and verifies SQLite integrity and foreign keys.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = PROJECT_ROOT / "database" / "behzad_ai.sqlite3"
DEFAULT_REPORT_DIR = PROJECT_ROOT / "PROJECT_CONTROL" / "DB_AUDITS"
TSETMC_SOURCE = "tsetmc_cdn_unofficial"
ALLOWED_DATASETS = {"market_watch", "market_watch_current"}
NORMALIZATION_VERSION = "tsetmc_quote_alias_v2"


def parse_object(value: str | dict | None) -> dict | None:
    if isinstance(value, dict):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def positive_number(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if number <= 0:
        return None
    return number


def build_plan(rows: Iterable[dict]) -> tuple[list[dict], dict[str, int]]:
    """Return safe normalized_json replacements and explicit skip counters."""
    plans: list[dict] = []
    counts = {
        "scanned": 0,
        "eligible": 0,
        "updated": 0,
        "skipped_source_or_dataset": 0,
        "skipped_invalid_json": 0,
        "skipped_missing_extremes": 0,
        "skipped_inconsistent_extremes": 0,
    }
    for row in rows:
        counts["scanned"] += 1
        if row.get("source_id") != TSETMC_SOURCE or row.get("dataset_type") not in ALLOWED_DATASETS:
            counts["skipped_source_or_dataset"] += 1
            continue
        raw = parse_object(row.get("raw_json"))
        normalized = parse_object(row.get("normalized_json"))
        if raw is None or normalized is None:
            counts["skipped_invalid_json"] += 1
            continue
        high = positive_number(raw.get("pmx"))
        low = positive_number(raw.get("pmn"))
        if high is None or low is None:
            counts["skipped_missing_extremes"] += 1
            continue
        if high < low:
            counts["skipped_inconsistent_extremes"] += 1
            continue

        counts["eligible"] += 1
        updated = dict(normalized)
        updated["high_price"] = int(high) if high.is_integer() else high
        updated["low_price"] = int(low) if low.is_integer() else low
        updated["normalization_version"] = NORMALIZATION_VERSION
        plans.append({
            "record_id": int(row["record_id"]),
            "old_normalized_json": row["normalized_json"],
            "new_normalized_json": json.dumps(
                updated, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ),
        })
    counts["updated"] = len(plans)
    return plans, counts


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(database: Path, *, apply: bool = False, batch_id: int | None = None,
        report_dir: Path = DEFAULT_REPORT_DIR) -> dict:
    if not database.is_file():
        raise FileNotFoundError(f"DATABASE_NOT_FOUND: {database}")
    before = file_sha256(database)
    connection = sqlite3.connect(str(database))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        where = "source_id=? AND dataset_type IN (?,?)"
        params: list[object] = [TSETMC_SOURCE, *sorted(ALLOWED_DATASETS)]
        if batch_id is not None:
            where += " AND batch_id=?"
            params.append(batch_id)
        rows = [dict(row) for row in connection.execute(
            f"""SELECT record_id,source_id,dataset_type,batch_id,raw_json,
                       normalized_json,content_hash
                FROM market_data_records WHERE {where} ORDER BY record_id""",
            params,
        )]
        plans, counts = build_plan(rows)
        report = {
            "package": "DB-04-REPROCESS-MARKET-WATCH-PRICES",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "mode": "apply" if apply else "dry_run",
            "database": str(database),
            "batch_id": batch_id,
            "database_sha256_before": before,
            "database_writes": 0,
            "schema_changes": 0,
            "raw_payloads_modified": 0,
            "content_hashes_modified": 0,
            "counts": counts,
            "source_fields_used": ["pmx", "pmn"],
            "source_fields_not_used_as_traded_extremes": ["pMax", "pMin"],
            "normalization_version": NORMALIZATION_VERSION,
        }
        if not apply:
            report["status"] = "DRY_RUN_READY" if plans else "NO_ELIGIBLE_RECORDS"
            report["database_sha256_after"] = before
            report["database_unchanged"] = True
        else:
            if not plans:
                report["status"] = "NO_ELIGIBLE_RECORDS"
                report["database_sha256_after"] = before
                report["database_unchanged"] = True
            else:
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                backup_dir = PROJECT_ROOT / "PROJECT_CONTROL" / "backups"
                backup_dir.mkdir(parents=True, exist_ok=True)
                backup = backup_dir / f"pre_db04_price_reprocess_{stamp}.sqlite3"
                destination = sqlite3.connect(str(backup))
                connection.backup(destination)
                destination.close()
                report["backup_path"] = str(backup)
                report["backup_sha256"] = file_sha256(backup)

                updated = 0
                try:
                    connection.execute("BEGIN IMMEDIATE")
                    for plan in plans:
                        cursor = connection.execute(
                            """UPDATE market_data_records
                               SET normalized_json=?
                               WHERE record_id=? AND normalized_json=?""",
                            (plan["new_normalized_json"], plan["record_id"],
                             plan["old_normalized_json"]),
                        )
                        updated += cursor.rowcount
                    if updated != len(plans):
                        raise RuntimeError("CONCURRENT_CHANGE_DETECTED")
                    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
                    violations = connection.execute("PRAGMA foreign_key_check").fetchall()
                    if integrity != "ok" or violations:
                        raise RuntimeError("POST_APPLY_DATABASE_VALIDATION_FAILED")
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise
                after = file_sha256(database)
                report.update({
                    "status": "PASS",
                    "database_writes": updated,
                    "updated_records": updated,
                    "integrity_check": integrity,
                    "foreign_key_violations": len(violations),
                    "database_sha256_after": after,
                    "database_unchanged": before == after,
                })
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / (
            f"DB04_PRICE_REPROCESS_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
        )
        report["report_path"] = str(report_path)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DB)
    parser.add_argument("--batch-id", type=int)
    parser.add_argument("--apply", action="store_true",
                        help="Create a backup and apply safe normalized-field corrections.")
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    args = parser.parse_args()
    result = run(args.database, apply=args.apply, batch_id=args.batch_id,
                 report_dir=args.report_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
