#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import hashlib
import json
import re
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

PACKAGE = "DB-03G"
BATCH_ID = 1
SOURCE_ID = "tsetmc_cdn_unofficial"
DATASET_TYPE = "market_watch"

TARGETS = {
    "15519769256883158": "اعتبار2",
    "17880257387458062": "كامياب2",
    "27849713918268133": "آكام2",
    "29823003612377000": "بمان2",
    "29884261753438378": "ياقوت2",
    "32182002841162942": "بازده2",
    "36416491029266571": "زمرد2",
    "36952679871949516": "ريتون2",
    "44215112373339904": "كهربا2",
    "45333947259496713": "صايند2",
    "45928267225042656": "هماي2",
    "66220730726109607": "طلوع2",
    "6669895329401799": "دينا2",
}


def dump(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        default=str,
    )


def sha(value):
    if isinstance(value, str):
        payload = value.encode("utf-8")
    elif isinstance(value, (bytes, bytearray, memoryview)):
        payload = bytes(value)
    else:
        payload = dump(value).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def parse_json(value):
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    return json.loads(value)


def pick(row, *keys):
    for key in keys:
        value = row.get(key)
        if value is not None and value != "":
            return value
    return None


def canonical_time(value):
    if value is None:
        return None

    value = str(value).strip()

    if not value or value in ("0", "000000"):
        return None

    if re.fullmatch(r"\d{1,2}:\d{2}:\d{2}", value):
        h, m, s = map(int, value.split(":"))
    elif re.fullmatch(r"\d{1,2}:\d{2}", value):
        h, m = map(int, value.split(":"))
        s = 0
    elif re.fullmatch(r"\d{5,6}", value):
        value = value.zfill(6)
        h, m, s = int(value[:2]), int(value[2:4]), int(value[4:6])
    else:
        return None

    if h > 23 or m > 59 or s > 59:
        return None

    return f"{h:02d}:{m:02d}:{s:02d}"


def normalize(row):
    iid = str(pick(row, "insCode", "instrument_id", "inscode") or "")
    symbol = pick(row, "lva", "symbol", "lVal18AFC")

    source_time = canonical_time(
        pick(row, "hEven", "time", "source_time")
    )

    return {
        "instrument_id": iid,
        "symbol": symbol,
        "last_price": pick(row, "pDrCotVal", "last_price"),
        "closing_price": pick(row, "pClosing", "closing_price"),
        "previous_close": pick(
            row, "priceYesterday", "yClose", "pYesterday",
            "previous_close"
        ),
        "open_price": pick(row, "priceFirst", "pFirst", "open"),
        "high_price": pick(row, "priceMax", "pMax", "high"),
        "low_price": pick(row, "priceMin", "pMin", "low"),
        "volume": pick(row, "qTotTran5J", "volume"),
        "value": pick(row, "qTotCap", "value"),
        "trade_count": pick(row, "zTotTran", "tradeCount"),
        "source_date": pick(row, "dEven", "date", "lastDate"),
        "source_time": source_time,
        "price_unit": None,
        "volume_unit": None,
        "adjustment_status": "unknown",
        "normalization_version": "db03_tsetmc_market_watch_v1",
    }


def extract_rows(metadata_json):
    metadata = parse_json(metadata_json)
    raw = metadata.get("raw_response_json")

    if raw is None:
        raise RuntimeError("raw_response_json missing from batch metadata")

    raw = parse_json(raw)

    if not isinstance(raw, dict):
        raise RuntimeError("Raw response is not a JSON object")

    rows = raw.get("marketwatch")

    if not isinstance(rows, list):
        raise RuntimeError("marketwatch list missing from raw response")

    return rows


def get_columns(conn, table):
    return {
        row["name"]
        for row in conn.execute(f"PRAGMA table_info({table})")
    }


def validate_schema(conn):
    required = {
        "market_data_records": {
            "record_id", "instrument_id", "symbol", "dataset_type",
            "observation_time", "received_at", "source_id",
            "source_record_id", "raw_json", "normalized_json",
            "content_hash", "quality_status", "adjustment_status",
            "unit_metadata_json", "batch_id",
        },
        "market_data_batches": {
            "batch_id", "source_id", "dataset_type", "started_at",
            "record_count", "inserted_count", "duplicate_count",
            "rejected_count", "status", "metadata_json",
        },
        "market_data_quality_issues": {
            "issue_id", "record_id", "batch_id", "instrument_id",
            "issue_code", "severity", "details_json", "detected_at",
            "resolved_at",
        },
        "instruments": {"instrument_id", "symbol"},
    }

    for table, expected in required.items():
        actual = get_columns(conn, table)
        missing = expected - actual
        if missing:
            raise RuntimeError(
                f"Schema mismatch in {table}; missing={sorted(missing)}"
            )


def load_plan(conn):
    validate_schema(conn)

    batch = conn.execute(
        """
        SELECT *
        FROM market_data_batches
        WHERE batch_id = ?
        """,
        (BATCH_ID,),
    ).fetchone()

    if batch is None:
        raise RuntimeError("Batch 1 not found")

    if batch["source_id"] != SOURCE_ID:
        raise RuntimeError("Batch source_id mismatch")

    if batch["dataset_type"] != DATASET_TYPE:
        raise RuntimeError("Batch dataset_type mismatch")

    if batch["status"] != "partial":
        raise RuntimeError(
            f"Batch status is {batch['status']}, expected partial"
        )

    if batch["record_count"] != 4361:
        raise RuntimeError(
            f"Unexpected batch record_count: {batch['record_count']}"
        )

    rows = extract_rows(batch["metadata_json"])

    if len(rows) != 4361:
        raise RuntimeError(
            f"Payload count mismatch: {len(rows)}"
        )

    found = {}

    for raw in rows:
        iid = str(pick(raw, "insCode", "instrument_id", "inscode") or "")
        if iid in TARGETS:
            if iid in found:
                raise RuntimeError(f"Duplicate target in payload: {iid}")
            found[iid] = raw

    if set(found) != set(TARGETS):
        missing = sorted(set(TARGETS) - set(found))
        raise RuntimeError(f"Payload targets missing: {missing}")

    plan = []

    for iid, expected_symbol in TARGETS.items():
        raw = found[iid]
        normalized = normalize(raw)

        if normalized["instrument_id"] != iid:
            raise RuntimeError(f"Instrument ID mismatch: {iid}")

        if not normalized["symbol"]:
            raise RuntimeError(f"Missing symbol in payload: {iid}")

        registered = conn.execute(
            """
            SELECT instrument_id, symbol
            FROM instruments
            WHERE instrument_id = ?
            """,
            (iid,),
        ).fetchone()

        if registered is None:
            raise RuntimeError(f"Instrument not registered: {iid}")

        if registered["symbol"] != expected_symbol:
            raise RuntimeError(
                f"Registered symbol mismatch for {iid}: "
                f"{registered['symbol']}"
            )

        if normalized["symbol"] != expected_symbol:
            raise RuntimeError(
                f"Payload symbol mismatch for {iid}: "
                f"{normalized['symbol']}"
            )

        content_hash = sha({
            "source_id": SOURCE_ID,
            "dataset_type": DATASET_TYPE,
            "instrument_id": iid,
            "raw": raw,
        })

        exists = conn.execute(
            """
            SELECT record_id
            FROM market_data_records
            WHERE content_hash = ?
            """,
            (content_hash,),
        ).fetchone()

        if exists:
            raise RuntimeError(
                f"Content hash already exists for {iid}"
            )

        issue = conn.execute(
            """
            SELECT COUNT(*) AS n
            FROM market_data_quality_issues
            WHERE batch_id = ?
              AND instrument_id = ?
              AND issue_code = 'INSTRUMENT_NOT_REGISTERED'
              AND resolved_at IS NULL
            """,
            (BATCH_ID, iid),
        ).fetchone()["n"]

        if issue != 1:
            raise RuntimeError(
                f"Expected exactly one unresolved rejection for {iid}; "
                f"found {issue}"
            )

        plan.append({
            "instrument_id": iid,
            "symbol": expected_symbol,
            "raw": raw,
            "normalized": normalized,
            "content_hash": content_hash,
        })

    if len(plan) != 13:
        raise RuntimeError("Target count is not 13")

    return batch, plan


def backup_database(db_path):
    backup_dir = Path("PROJECT_CONTROL/backups")
    backup_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"pre_db03g_replay_{stamp}.sqlite3"

    source = sqlite3.connect(str(db_path))
    destination = sqlite3.connect(str(backup_path))

    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()

    with open(backup_path, "rb") as file:
        backup_hash = sha(file.read())

    return str(backup_path), backup_hash


def apply_replay(conn, batch, plan):
    started_at = batch["started_at"]

    for item in plan:
        iid = item["instrument_id"]
        raw = item["raw"]
        normalized = item["normalized"]

        conn.execute(
            """
            INSERT INTO market_data_records (
                instrument_id,
                symbol,
                dataset_type,
                observation_time,
                received_at,
                source_id,
                source_record_id,
                raw_json,
                normalized_json,
                content_hash,
                quality_status,
                adjustment_status,
                unit_metadata_json,
                batch_id
            )
            VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                iid,
                item["symbol"],
                DATASET_TYPE,
                started_at,
                SOURCE_ID,
                iid,
                dump(raw),
                dump(normalized),
                item["content_hash"],
                "incomplete",
                "unknown",
                dump({
                    "price_unit": None,
                    "volume_unit": None,
                    "currency": None,
                }),
                BATCH_ID,
            ),
        )

        conn.execute(
            """
            INSERT INTO market_data_quality_issues (
                record_id,
                batch_id,
                instrument_id,
                issue_code,
                severity,
                field_name,
                details_json,
                detected_at,
                resolved_at
            )
            VALUES (
                last_insert_rowid(), ?, ?,
                'SOURCE_TIME_NOT_CANONICALIZED',
                'warning',
                'observation_time',
                ?, ?, NULL
            )
            """,
            (
                BATCH_ID,
                iid,
                dump({
                    "reason": (
                        "Source date is unavailable or zero. "
                        "Time-of-day was normalized only; "
                        "observation_time remains NULL."
                    ),
                    "source_time": normalized["source_time"],
                    "date_inference": False,
                    "timezone_inference": False,
                }),
                now(),
            ),
        )

        updated = conn.execute(
            """
            UPDATE market_data_quality_issues
            SET resolved_at = ?
            WHERE batch_id = ?
              AND instrument_id = ?
              AND issue_code = 'INSTRUMENT_NOT_REGISTERED'
              AND resolved_at IS NULL
            """,
            (now(), BATCH_ID, iid),
        )

        if updated.rowcount != 1:
            raise RuntimeError(
                f"Could not resolve original rejection for {iid}"
            )

    conn.execute(
        """
        UPDATE market_data_batches
        SET inserted_count = 4361,
            duplicate_count = 0,
            rejected_count = 0,
            status = 'completed',
            completed_at = ?
        WHERE batch_id = ?
        """,
        (now(), BATCH_ID),
    )


def verify_after_apply(conn):
    total = conn.execute(
        """
        SELECT COUNT(*) AS n
        FROM market_data_records
        WHERE batch_id = ?
        """,
        (BATCH_ID,),
    ).fetchone()["n"]

    if total != 4361:
        raise RuntimeError(f"Batch record count mismatch: {total}")

    unresolved = conn.execute(
        """
        SELECT COUNT(*) AS n
        FROM market_data_quality_issues
        WHERE batch_id = ?
          AND issue_code = 'INSTRUMENT_NOT_REGISTERED'
          AND resolved_at IS NULL
        """,
        (BATCH_ID,),
    ).fetchone()["n"]

    if unresolved != 0:
        raise RuntimeError(
            f"Unresolved instrument rejections remain: {unresolved}"
        )

    batch = conn.execute(
        """
        SELECT status, record_count, inserted_count,
               duplicate_count, rejected_count
        FROM market_data_batches
        WHERE batch_id = ?
        """,
        (BATCH_ID,),
    ).fetchone()

    if (
        batch["status"] != "completed"
        or batch["record_count"] != 4361
        or batch["inserted_count"] != 4361
        or batch["duplicate_count"] != 0
        or batch["rejected_count"] != 0
    ):
        raise RuntimeError("Batch counters do not match expected values")

    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"Integrity check failed: {integrity}")

    fk = conn.execute("PRAGMA foreign_key_check").fetchall()
    if fk:
        raise RuntimeError(f"Foreign key violations: {len(fk)}")

    return {
        "batch_records": total,
        "unresolved_rejections": unresolved,
        "batch_status": batch["status"],
        "inserted_count": batch["inserted_count"],
        "integrity_check": integrity,
        "foreign_key_violations": len(fk),
    }


def main():
    parser = argparse.ArgumentParser(
        description="DB-03G controlled replay of 13 rejected records"
    )
    parser.add_argument(
        "--db",
        required=True,
        help="Path to BEHZAD_AI SQLite database",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply the controlled replay",
    )
    args = parser.parse_args()

    db_path = Path(args.db)

    if not db_path.is_file():
        raise RuntimeError(f"Database not found: {db_path}")

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    backup_path = None
    backup_hash = None

    try:
        batch, plan = load_plan(conn)

        if not args.apply:
            print(json.dumps({
                "package": PACKAGE,
                "status": "READY_FOR_CONTROLLED_REPLAY",
                "mode": "dry_run",
                "database_unchanged": True,
                "batch_id": BATCH_ID,
                "payload_records": 4361,
                "target_records": len(plan),
                "registered_targets": len(plan),
                "new_content_hashes": len(plan),
                "targets": [
                    {
                        "instrument_id": x["instrument_id"],
                        "symbol": x["symbol"],
                    }
                    for x in plan
                ],
                "schema_changes": False,
                "network_requests": 0,
                "database_changes": 0,
                "date_inference": False,
                "timezone_inference": False,
            }, ensure_ascii=False, indent=2))
            return

        backup_path, backup_hash = backup_database(db_path)

        conn.execute("BEGIN IMMEDIATE")

        # Revalidate inside the write transaction.
        batch, plan = load_plan(conn)

        apply_replay(conn, batch, plan)
        result = verify_after_apply(conn)

        conn.commit()

        print(json.dumps({
            "package": PACKAGE,
            "status": "PASS",
            "mode": "apply",
            "batch_id": BATCH_ID,
            "replayed_records": len(plan),
            "resolved_rejections": 13,
            "backup_path": backup_path,
            "backup_sha256": backup_hash,
            "schema_changes": False,
            "network_requests": 0,
            "date_inference": False,
            "timezone_inference": False,
            **result,
        }, ensure_ascii=False, indent=2))

    except Exception as exc:
        if conn.in_transaction:
            conn.rollback()

        print(json.dumps({
            "package": PACKAGE,
            "status": "FAILED",
            "error": str(exc),
            "database_mutation": (
                "transaction rolled back"
                if args.apply
                else "none; dry-run"
            ),
            "backup_path": backup_path,
        }, ensure_ascii=False, indent=2))

        sys.exit(1)

    finally:
        conn.close()


if __name__ == "__main__":
    main()
