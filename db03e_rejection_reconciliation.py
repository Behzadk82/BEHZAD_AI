
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
BEHZAD_AI - DB-03E
Rejected Market Watch Records Reconciliation

READ ONLY:
- No INSERT / UPDATE / DELETE
- No schema migration
- No network access
- SHA256 verification before and after
"""

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone


TARGETS = {
    "36416491029266571": "زمرد2",
    "17880257387458062": "كامياب2",
    "29823003612377000": "بمان2",
    "29884261753438378": "ياقوت2",
    "66220730726109607": "طلوع2",
    "44215112373339904": "كهربا2",
    "36952679871949516": "ريتون2",
    "32182002841162942": "بازده2",
    "6669895329401799": "دينا2",
    "45928267225042656": "هماي2",
    "15519769256883158": "اعتبار2",
    "27849713918268133": "آكام2",
    "45333947259496713": "صايند2",
}


def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def table_exists(conn, table):
    row = conn.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type='table' AND name=?
        """,
        (table,)
    ).fetchone()

    return row is not None


def get_columns(conn, table):
    return [
        row[1]
        for row in conn.execute(
            f'PRAGMA table_info("{table}")'
        ).fetchall()
    ]


def parse_json(value):
    if value is None:
        return None

    if isinstance(value, (dict, list)):
        return value

    try:
        return json.loads(value)
    except (ValueError, TypeError):
        return None


def search_nested(obj, target_ids, found, path="$"):
    """
    Search recursively for target instrument IDs.
    Preserve the path and matched record.
    """

    if isinstance(obj, dict):

        matched = []

        for key, value in obj.items():

            if str(value) in target_ids:
                matched.append(str(value))

        for instrument_id in matched:

            found.setdefault(instrument_id, []).append({
                "path": path,
                "keys": list(obj.keys()),
                "record": obj
            })

        for key, value in obj.items():

            search_nested(
                value,
                target_ids,
                found,
                f"{path}.{key}"
            )

    elif isinstance(obj, list):

        for index, value in enumerate(obj):

            search_nested(
                value,
                target_ids,
                found,
                f"{path}[{index}]"
            )

    elif isinstance(obj, str):

        if obj in target_ids:

            found.setdefault(obj, []).append({
                "path": path,
                "keys": [],
                "record": obj
            })


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--db",
        required=True
    )

    parser.add_argument(
        "--output-dir",
        default="PROJECT_CONTROL/DB_AUDITS"
    )

    args = parser.parse_args()

    db_path = Path(args.db).resolve()

    if not db_path.exists():
        raise SystemExit(
            f"Database not found: {db_path}"
        )

    before_hash = sha256_file(db_path)

    # Strict read-only connection
    conn = sqlite3.connect(
        f"file:{db_path.as_posix()}?mode=ro",
        uri=True
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA query_only=ON")
    conn.execute("PRAGMA foreign_keys=ON")

    required_tables = [
        "market_data_records",
        "market_data_batches",
        "market_data_quality_issues",
        "instruments",
    ]

    missing_tables = [
        table for table in required_tables
        if not table_exists(conn, table)
    ]

    if missing_tables:
        conn.close()
        raise SystemExit(
            "Missing required tables: "
            + ", ".join(missing_tables)
        )

    report = {
        "package": "DB-03E",
        "status": "PASS_READ_ONLY_DIAGNOSTIC",
        "database": str(db_path),
        "database_sha256_before": before_hash,
        "targets": [
            {
                "instrument_id": key,
                "symbol": value
            }
            for key, value in TARGETS.items()
        ],
        "target_count": len(TARGETS),
        "quality_issues": [],
        "batch_1": {},
        "envelope_search": {},
        "registration": {},
        "existing_market_records": {},
        "decision": None,
        "network_requests": 0,
        "database_changes": 0,
        "schema_changes": False,
    }

    target_ids = set(TARGETS)

    # -------------------------------------------------
    # 1. Inspect rejection quality issues
    # -------------------------------------------------

    issue_columns = get_columns(
        conn,
        "market_data_quality_issues"
    )

    issue_rows = conn.execute(
        """
        SELECT *
        FROM market_data_quality_issues
        WHERE issue_code = ?
        ORDER BY issue_id
        """,
        ("INSTRUMENT_NOT_REGISTERED",)
    ).fetchall()

    for row in issue_rows:

        item = dict(row)

        instrument_id = str(
            item.get("instrument_id", "")
        )

        if instrument_id not in target_ids:
            continue

        report["quality_issues"].append({
            "issue_id": item.get("issue_id"),
            "batch_id": item.get("batch_id"),
            "instrument_id": instrument_id,
            "symbol": TARGETS[instrument_id],
            "issue_code": item.get("issue_code"),
            "severity": item.get("severity"),
            "details": parse_json(
                item.get("details_json")
            )
        })

    # -------------------------------------------------
    # 2. Inspect Batch 1
    # -------------------------------------------------

    batch_columns = get_columns(
        conn,
        "market_data_batches"
    )

    batch_rows = conn.execute(
        """
        SELECT *
        FROM market_data_batches
        WHERE batch_id = 1
        """
    ).fetchall()

    envelope_matches = {}
    batch_payload_status = []

    for row in batch_rows:

        batch = dict(row)

        batch_info = {}

        for field in (
            "batch_id",
            "source_id",
            "dataset_type",
            "record_count",
            "inserted_count",
            "duplicate_count",
            "rejected_count",
            "status",
        ):

            if field in batch:
                batch_info[field] = batch[field]

        report["batch_1"] = batch_info

        # Inspect every JSON-like column in Batch 1.
        for column in batch_columns:

            value = batch.get(column)

            if value is None:
                continue

            parsed = parse_json(value)

            if parsed is None:
                continue

            found = {}

            search_nested(
                parsed,
                target_ids,
                found
            )

            envelope_matches[column] = {
                "matched_ids": sorted(found.keys()),
                "match_count": {
                    key: len(items)
                    for key, items in found.items()
                },
                "sample_paths": {
                    key: [
                        item["path"]
                        for item in items[:5]
                    ]
                    for key, items in found.items()
                }
            }

            batch_payload_status.append({
                "column": column,
                "valid_json": True,
                "matched_target_count": len(found)
            })

    report["envelope_search"] = {
        "columns_inspected": batch_payload_status,
        "results": envelope_matches
    }

    # -------------------------------------------------
    # 3. Check current instrument registration
    # -------------------------------------------------

    instrument_columns = get_columns(
        conn,
        "instruments"
    )

    possible_id_columns = [
        "instrument_id",
        "ins_code",
        "insCode",
        "id"
    ]

    id_column = next(
        (
            column
            for column in possible_id_columns
            if column in instrument_columns
        ),
        None
    )

    if id_column:

        placeholders = ",".join(
            "?" for _ in TARGETS
        )

        query = f"""
            SELECT CAST("{id_column}" AS TEXT)
            FROM instruments
            WHERE CAST("{id_column}" AS TEXT)
            IN ({placeholders})
        """

        registered = {
            str(row[0])
            for row in conn.execute(
                query,
                list(TARGETS.keys())
            ).fetchall()
        }

        report["registration"] = {
            "id_column": id_column,
            "registered_count": len(registered),
            "registered_ids": sorted(registered),
            "missing_ids": sorted(
                target_ids - registered
            )
        }

    else:

        report["registration"] = {
            "status": "UNRESOLVED",
            "columns": instrument_columns
        }

    # -------------------------------------------------
    # 4. Check whether rejected IDs already have records
    # -------------------------------------------------

    record_columns = get_columns(
        conn,
        "market_data_records"
    )

    record_id_column = next(
        (
            column
            for column in (
                "instrument_id",
                "ins_code",
                "insCode"
            )
            if column in record_columns
        ),
        None
    )

    if record_id_column:

        placeholders = ",".join(
            "?" for _ in TARGETS
        )

        query = f"""
            SELECT CAST("{record_id_column}" AS TEXT),
                   COUNT(*)
            FROM market_data_records
            WHERE CAST("{record_id_column}" AS TEXT)
            IN ({placeholders})
            GROUP BY CAST("{record_id_column}" AS TEXT)
        """

        existing = {
            str(row[0]): row[1]
            for row in conn.execute(
                query,
                list(TARGETS.keys())
            ).fetchall()
        }

        report["existing_market_records"] = {
            "instrument_count_with_records": len(existing),
            "records_by_instrument": existing,
            "target_ids_without_records": sorted(
                target_ids - set(existing)
            )
        }

    else:

        report["existing_market_records"] = {
            "status": "UNRESOLVED_SCHEMA",
            "columns": record_columns
        }

    # -------------------------------------------------
    # 5. Determine replay possibility
    # -------------------------------------------------

    all_found = set()

    for info in envelope_matches.values():

        all_found.update(
            info.get("matched_ids", [])
        )

    issue_ids = {
        item["instrument_id"]
        for item in report["quality_issues"]
    }

    report["reconciliation"] = {
        "quality_issue_rows": len(
            report["quality_issues"]
        ),
        "distinct_rejected_ids": len(issue_ids),
        "found_in_batch_payload": len(all_found),
        "not_found_in_batch_payload": len(
            target_ids - all_found
        ),
        "found_ids": sorted(all_found),
        "not_found_ids": sorted(
            target_ids - all_found
        )
    }

    if len(all_found) == 13:

        report["decision"] = (
            "ALL_13_FOUND_IN_BATCH_1_PAYLOAD. "
            "A controlled replay can be designed."
        )

    elif len(all_found) > 0:

        report["decision"] = (
            "PARTIAL_PAYLOAD_RECOVERY. "
            "Do not replay missing records without verified source data."
        )

    else:

        report["decision"] = (
            "NO_TARGET_ROWS_FOUND_IN_BATCH_PAYLOAD. "
            "A verified source refetch is required."
        )

    if len(issue_ids) != 13:

        report["issue_count_warning"] = (
            "Expected 13 distinct rejection IDs, "
            f"found {len(issue_ids)}."
        )

    conn.close()

    # -------------------------------------------------
    # 6. Verify database unchanged
    # -------------------------------------------------

    after_hash = sha256_file(db_path)

    report["database_sha256_after"] = after_hash

    report["database_file_unchanged"] = (
        before_hash == after_hash
    )

    if before_hash != after_hash:

        report["status"] = (
            "FAIL_DATABASE_HASH_CHANGED"
        )

    # -------------------------------------------------
    # 7. Save diagnostic report
    # -------------------------------------------------

    output_dir = Path(args.output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%SZ")

    output_file = (
        output_dir
        / f"DB03E_RECONCILIATION_{timestamp}.json"
    )

    output_file.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    report["json_report"] = str(
        output_file.resolve()
    )

    print(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2
        )
    )


if __name__ == "__main__":
    main()
