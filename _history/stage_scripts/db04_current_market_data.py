#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import hashlib
import json
import sqlite3
import sys
import shutil
from pathlib import Path
from datetime import datetime, timezone

from src.data.providers import TsetmcProvider


PACKAGE = "DB-04"
SOURCE_ID = "tsetmc_cdn_unofficial"
DATASET = "market_watch_current"
NORMALIZATION_VERSION = "db04_market_watch_current_v1"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def dump(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
        allow_nan=False,
    )


def sha(value):
    if isinstance(value, bytes):
        payload = value
    elif isinstance(value, str):
        payload = value.encode("utf-8")
    else:
        payload = dump(value).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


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

    try:
        if ":" in value:
            parts = value.split(":")
            if len(parts) == 2:
                h, m = map(int, parts)
                s = 0
            elif len(parts) == 3:
                h, m, s = map(int, parts)
            else:
                return None
        else:
            value = value.zfill(6)
            if not value.isdigit() or len(value) != 6:
                return None
            h, m, s = int(value[:2]), int(value[2:4]), int(value[4:6])

        if h > 23 or m > 59 or s > 59:
            return None

        return f"{h:02d}:{m:02d}:{s:02d}"
    except (ValueError, TypeError):
        return None


def normalize(row):
    iid = str(pick(
        row, "insCode", "inscode", "instrumentId",
        "instrumentID", "instrument_id", "insID", "insId", "id"
    ) or "").strip()

    symbol = pick(
        row, "lva", "lVa", "LVA", "lVal18AFC",
        "symbol", "ticker", "Symbol",
        "shortName", "shortname", "instrumentName"
    )

    source_time = canonical_time(
        pick(row, "hEven", "time", "source_time")
    )

    source_date = pick(row, "dEven", "date", "lastDate")

    return {
        "instrument_id": iid,
        "symbol": str(symbol).strip() if symbol is not None else None,
        "last_price": pick(row, "pDrCotVal", "last_price"),
        "closing_price": pick(row, "pClosing", "closing_price"),
        "previous_close": pick(
            row, "priceYesterday", "yClose",
            "pYesterday", "previous_close"
        ),
        "open_price": pick(row, "priceFirst", "pFirst", "open"),
        "high_price": pick(row, "priceMax", "pMax", "high"),
        "low_price": pick(row, "priceMin", "pMin", "low"),
        "volume": pick(row, "qTotTran5J", "volume"),
        "value": pick(row, "qTotCap", "value"),
        "trade_count": pick(row, "zTotTran", "tradeCount"),
        "source_date": source_date,
        "source_time": source_time,
        "price_unit": None,
        "volume_unit": None,
        "adjustment_status": "unknown",
        "normalization_version": NORMALIZATION_VERSION,
    }


def validate_schema(conn):
    required = {
        "instruments": {
            "instrument_id", "symbol"
        },
        "data_sources": {
            "source_id", "enabled", "trust_level"
        },
        "market_data_records": {
            "record_id", "instrument_id", "symbol",
            "dataset_type", "observation_time", "received_at",
            "source_id", "source_record_id", "raw_json",
            "normalized_json", "content_hash", "quality_status",
            "adjustment_status", "unit_metadata_json", "batch_id"
        },
        "market_data_batches": {
            "batch_id", "source_id", "dataset_type",
            "started_at", "completed_at", "record_count",
            "inserted_count", "duplicate_count", "rejected_count",
            "status", "metadata_json"
        },
        "market_data_quality_issues": {
            "issue_id", "record_id", "batch_id", "instrument_id",
            "issue_code", "severity", "field_name",
            "details_json", "detected_at", "resolved_at"
        },
        "market_data_source_status": {
            "source_id", "source_name", "source_type", "enabled",
            "last_attempt_at", "last_success_at", "last_status",
            "last_error", "metadata_json"
        },
    }

    for table, expected in required.items():
        rows = conn.execute(
            f'PRAGMA table_info("{table}")'
        ).fetchall()
        actual = {r["name"] for r in rows}
        missing = expected - actual

        if missing:
            raise RuntimeError(
                f"Schema mismatch: {table}; missing={sorted(missing)}"
            )


def open_database(path):
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def validate_source(conn):
    source = conn.execute(
        """
        SELECT source_id, enabled, trust_level
        FROM data_sources
        WHERE source_id=?
        """,
        (SOURCE_ID,),
    ).fetchone()

    if source is None:
        raise RuntimeError("TSETMC source is not registered")

    if int(source["enabled"]) != 1:
        raise RuntimeError("TSETMC source is disabled")

    return dict(source)


def fetch_market_watch():
    provider = TsetmcProvider()
    rows = provider.market_watch()
    raw = getattr(provider, "last_market_watch_raw", None)

    if not isinstance(rows, list):
        raise RuntimeError("TSETMC market_watch did not return a list")

    if not isinstance(raw, (dict, list)):
        raise RuntimeError("Raw TSETMC response was not preserved")

    return rows, raw


def prepare_records(conn, rows):
    registered = {
        str(r["instrument_id"]): r["symbol"]
        for r in conn.execute(
            "SELECT instrument_id, symbol FROM instruments"
        )
    }

    prepared = []
    rejected = []
    seen = set()

    for index, raw in enumerate(rows):
        if not isinstance(raw, dict):
            rejected.append({
                "index": index,
                "reason": "NON_OBJECT_ROW",
            })
            continue

        normalized = normalize(raw)
        iid = normalized["instrument_id"]

        if not iid or not normalized["symbol"]:
            rejected.append({
                "index": index,
                "instrument_id": iid or None,
                "reason": "MISSING_INSTRUMENT_ID_OR_SYMBOL",
            })
            continue

        if iid in seen:
            rejected.append({
                "index": index,
                "instrument_id": iid,
                "reason": "DUPLICATE_IN_PAYLOAD",
            })
            continue

        seen.add(iid)

        if iid not in registered:
            rejected.append({
                "index": index,
                "instrument_id": iid,
                "symbol": normalized["symbol"],
                "reason": "INSTRUMENT_NOT_REGISTERED",
            })
            continue

        if registered[iid] != normalized["symbol"]:
            rejected.append({
                "index": index,
                "instrument_id": iid,
                "symbol": normalized["symbol"],
                "registered_symbol": registered[iid],
                "reason": "SYMBOL_IDENTITY_MISMATCH",
            })
            continue

        content_hash = sha({
            "source_id": SOURCE_ID,
            "dataset_type": DATASET,
            "instrument_id": iid,
            "raw": raw,
        })

        existing = conn.execute(
            """
            SELECT record_id
            FROM market_data_records
            WHERE content_hash=?
            """,
            (content_hash,),
        ).fetchone()

        prepared.append({
            "instrument_id": iid,
            "symbol": normalized["symbol"],
            "raw": raw,
            "normalized": normalized,
            "content_hash": content_hash,
            "already_exists": existing is not None,
        })

    return prepared, rejected


def make_backup(db_path):
    directory = Path("PROJECT_CONTROL/backups")
    directory.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = directory / f"pre_db04_market_watch_{stamp}.sqlite3"

    source = sqlite3.connect(str(db_path))
    destination = sqlite3.connect(str(backup))

    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()

    with backup.open("rb") as f:
        backup_hash = sha(f.read())

    # Confirm the backup can be opened and passes SQLite integrity check.
    check = sqlite3.connect(str(backup))
    try:
        integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"Backup integrity failed: {integrity}")
    finally:
        check.close()

    return str(backup), backup_hash


def add_quality_issue(
    conn, record_id, batch_id, iid,
    code, severity, field_name, details
):
    conn.execute(
        """
        INSERT INTO market_data_quality_issues (
            record_id, batch_id, instrument_id,
            issue_code, severity, field_name,
            details_json, detected_at, resolved_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)
        """,
        (
            record_id,
            batch_id,
            iid,
            code,
            severity,
            field_name,
            dump(details),
            utc_now(),
        ),
    )


def apply_records(conn, rows, raw_payload, prepared, rejected):
    started = utc_now()
    received_at = started

    metadata = {
        "package": PACKAGE,
        "provider": SOURCE_ID,
        "response_type": type(raw_payload).__name__,
        "response_keys": (
            sorted(raw_payload.keys())
            if isinstance(raw_payload, dict) else []
        ),
        "raw_response_json": dump(raw_payload),
        "raw_response_sha256": sha(raw_payload),
        "normalization_version": NORMALIZATION_VERSION,
        "date_inference": False,
        "timezone_inference": False,
    }

    inserted = 0
    duplicates = 0
    rejected_count = len(rejected)

    cursor = conn.execute(
        """
        INSERT INTO market_data_batches (
            source_id, dataset_type, started_at,
            completed_at, record_count, inserted_count,
            duplicate_count, rejected_count, status, metadata_json
        )
        VALUES (?, ?, ?, NULL, ?, 0, 0, 0, 'running', ?)
        """,
        (
            SOURCE_ID,
            DATASET,
            started,
            len(rows),
            dump(metadata),
        ),
    )

    batch_id = cursor.lastrowid

    for item in prepared:
        if item["already_exists"]:
            duplicates += 1
            continue

        normalized = item["normalized"]
        raw = item["raw"]
        iid = item["instrument_id"]

        missing_fields = [
            field for field in (
                "last_price", "closing_price", "volume",
                "value", "trade_count"
            )
            if normalized.get(field) is None
        ]

        # The source date is not treated as a valid calendar date here.
        # A time-only field must never be converted into a full timestamp.
        quality_status = (
            "incomplete"
            if missing_fields or normalized["source_date"] in (None, 0, "0")
            else "valid"
        )

        cursor = conn.execute(
            """
            INSERT INTO market_data_records (
                instrument_id, symbol, dataset_type,
                observation_time, received_at,
                source_id, source_record_id,
                raw_json, normalized_json, content_hash,
                quality_status, adjustment_status,
                unit_metadata_json, batch_id
            )
            VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                iid,
                item["symbol"],
                DATASET,
                received_at,
                SOURCE_ID,
                iid,
                dump(raw),
                dump(normalized),
                item["content_hash"],
                quality_status,
                "unknown",
                dump({
                    "price_unit": None,
                    "volume_unit": None,
                    "currency": None,
                }),
                batch_id,
            ),
        )

        record_id = cursor.lastrowid
        inserted += 1

        if normalized["source_date"] in (None, 0, "0"):
            add_quality_issue(
                conn,
                record_id,
                batch_id,
                iid,
                "SOURCE_DATE_UNAVAILABLE",
                "warning",
                "observation_time",
                {
                    "source_date": normalized["source_date"],
                    "source_time": normalized["source_time"],
                    "observation_time": None,
                    "date_inference": False,
                    "timezone_inference": False,
                },
            )

        if missing_fields:
            add_quality_issue(
                conn,
                record_id,
                batch_id,
                iid,
                "MARKET_FIELDS_MISSING",
                "warning",
                "normalized_json",
                {"missing_fields": missing_fields},
            )

    for item in rejected:
        iid = item.get("instrument_id")
        code = item["reason"]

        add_quality_issue(
            conn,
            None,
            batch_id,
            iid,
            code,
            "error",
            "instrument_id",
            item,
        )

    if rejected_count:
        status = "partial" if inserted or duplicates else "failed"
    else:
        status = "completed"

    conn.execute(
        """
        UPDATE market_data_batches
        SET completed_at=?,
            inserted_count=?,
            duplicate_count=?,
            rejected_count=?,
            status=?
        WHERE batch_id=?
        """,
        (
            utc_now(),
            inserted,
            duplicates,
            rejected_count,
            status,
            batch_id,
        ),
    )

    error_summary = (
        f"{rejected_count} rejected rows"
        if rejected_count else None
    )

    conn.execute(
        """
        INSERT INTO market_data_source_status (
            source_id, source_name, source_type, enabled,
            last_attempt_at, last_success_at, last_status,
            last_error, metadata_json
        )
        VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?)
        ON CONFLICT(source_id) DO UPDATE SET
            last_attempt_at=excluded.last_attempt_at,
            last_success_at=CASE
                WHEN excluded.last_status IN ('completed','partial')
                THEN excluded.last_success_at
                ELSE market_data_source_status.last_success_at
            END,
            last_status=excluded.last_status,
            last_error=excluded.last_error,
            metadata_json=excluded.metadata_json
        """,
        (
            SOURCE_ID,
            "TSETMC CDN",
            "market_data",
            started,
            utc_now() if inserted else None,
            status,
            error_summary,
            dump({
                "batch_id": batch_id,
                "records_seen": len(rows),
                "inserted": inserted,
                "duplicates": duplicates,
                "rejected": rejected_count,
                "dataset_type": DATASET,
            }),
        ),
    )

    return {
        "batch_id": batch_id,
        "records_seen": len(rows),
        "inserted": inserted,
        "duplicates": duplicates,
        "rejected": rejected_count,
        "batch_status": status,
    }


def verify(conn, batch_id, expected):
    batch = conn.execute(
        """
        SELECT *
        FROM market_data_batches
        WHERE batch_id=?
        """,
        (batch_id,),
    ).fetchone()

    actual = conn.execute(
        """
        SELECT COUNT(*) AS n
        FROM market_data_records
        WHERE batch_id=?
        """,
        (batch_id,),
    ).fetchone()["n"]

    if actual != expected["inserted"]:
        raise RuntimeError(
            f"Inserted record verification failed: {actual}"
        )

    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"Database integrity failed: {integrity}")

    fk = conn.execute("PRAGMA foreign_key_check").fetchall()
    if fk:
        raise RuntimeError(
            f"Foreign key violations: {len(fk)}"
        )

    if batch["status"] != expected["batch_status"]:
        raise RuntimeError("Batch status verification failed")

    return {
        "stored_records_verified": actual,
        "batch_status": batch["status"],
        "integrity_check": integrity,
        "foreign_key_violations": len(fk),
    }


def main():
    parser = argparse.ArgumentParser(
        description="BEHZAD_AI DB-04 current market data ingestion"
    )
    parser.add_argument("--db", required=True)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Persist fetched TSETMC market data",
    )
    args = parser.parse_args()

    db_path = Path(args.db)
    if not db_path.is_file():
        raise RuntimeError(f"Database not found: {db_path}")

    conn = open_database(db_path)

    try:
        validate_schema(conn)
        source = validate_source(conn)

        # Real provider request. Dry-run does not write to the database.
        rows, raw_payload = fetch_market_watch()
        prepared, rejected = prepare_records(conn, rows)

        inserted_candidates = sum(
            1 for x in prepared if not x["already_exists"]
        )
        duplicate_candidates = sum(
            1 for x in prepared if x["already_exists"]
        )

        if not args.apply:
            print(json.dumps({
                "package": PACKAGE,
                "status": "READY_FOR_APPLY",
                "mode": "dry_run",
                "database_changed": False,
                "source_id": SOURCE_ID,
                "source_trust_level": source["trust_level"],
                "dataset_type": DATASET,
                "records_received": len(rows),
                "registered_records": len(prepared),
                "new_records": inserted_candidates,
                "existing_duplicates": duplicate_candidates,
                "rejected_records": len(rejected),
                "rejection_reasons": {
                    code: sum(1 for x in rejected if x["reason"] == code)
                    for code in sorted({x["reason"] for x in rejected})
                },
                "raw_payload_preserved_in_memory": True,
                "schema_changes": False,
                "date_inference": False,
                "timezone_inference": False,
                "apply_command": (
                    "python db04_current_market_data.py "
                    "--db database/behzad_ai.sqlite3 --apply"
                ),
            }, ensure_ascii=False, indent=2))
            return

        backup_path, backup_hash = make_backup(db_path)

        conn.execute("BEGIN IMMEDIATE")

        # Revalidate source and identity mapping under the write lock.
        validate_schema(conn)
        validate_source(conn)
        prepared, rejected = prepare_records(conn, rows)

        result = apply_records(
            conn, rows, raw_payload, prepared, rejected
        )

        checks = verify(conn, result["batch_id"], result)
        conn.commit()

        print(json.dumps({
            "package": PACKAGE,
            "status": "PASS",
            "mode": "apply",
            "source_id": SOURCE_ID,
            "dataset_type": DATASET,
            "backup_path": backup_path,
            "backup_sha256": backup_hash,
            "schema_changes": False,
            "network_requests": 1,
            "date_inference": False,
            "timezone_inference": False,
            **result,
            **checks,
        }, ensure_ascii=False, indent=2))

    except Exception as exc:
        if conn.in_transaction:
            conn.rollback()

        print(json.dumps({
            "package": PACKAGE,
            "status": "FAILED",
            "error": str(exc),
            "database_transaction": (
                "rolled_back" if args.apply else "not_started"
            ),
            "schema_changes": False,
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    finally:
        conn.close()


if __name__ == "__main__":
    main()
