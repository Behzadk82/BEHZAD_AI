
#!/usr/bin/env python3
import argparse
import sqlite3
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def qi(name):
    return '"' + name.replace('"', '""') + '"'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    args = parser.parse_args()

    db = Path(args.db).resolve()
    if not db.is_file():
        raise SystemExit("DATABASE_NOT_FOUND: " + str(db))

    before = sha256(db)
    con = sqlite3.connect(
        "file:" + db.as_posix() + "?mode=ro",
        uri=True
    )
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")

    report = {
        "package": "DB-03F",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "RUNNING",
        "database": str(db),
        "read_only": True,
        "database_sha256_before": before,
        "tables": {},
        "batch_1": {},
        "payload_inspection": {},
        "replay_readiness": {}
    }

    try:
        table_names = [
            r["name"] for r in con.execute("""
                SELECT name FROM sqlite_master
                WHERE type='table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
            """)
        ]

        targets = [
            "market_data_records",
            "market_data_batches",
            "instruments",
            "instrument_identity_registry",
            "market_data_quality_issues"
        ]

        for table in targets:
            if table not in table_names:
                report["tables"][table] = {"exists": False}
                continue

            info = con.execute(
                f"PRAGMA table_info({qi(table)})"
            ).fetchall()

            indexes = con.execute(
                f"PRAGMA index_list({qi(table)})"
            ).fetchall()

            foreign_keys = con.execute(
                f"PRAGMA foreign_key_list({qi(table)})"
            ).fetchall()

            create_sql = con.execute("""
                SELECT sql FROM sqlite_master
                WHERE type='table' AND name=?
            """, (table,)).fetchone()

            count = con.execute(
                f"SELECT COUNT(*) FROM {qi(table)}"
            ).fetchone()[0]

            report["tables"][table] = {
                "exists": True,
                "row_count": count,
                "columns": [dict(x) for x in info],
                "indexes": [dict(x) for x in indexes],
                "foreign_keys": [dict(x) for x in foreign_keys],
                "create_sql": create_sql[0] if create_sql else None
            }

        if "market_data_batches" in table_names:
            batch = con.execute("""
                SELECT * FROM market_data_batches
                WHERE batch_id=1
            """).fetchone()

            if batch:
                batch_data = dict(batch)
                report["batch_1"]["columns"] = list(batch_data.keys())

                for key, value in batch_data.items():
                    if isinstance(value, str) and len(value) > 2000:
                        report["batch_1"][key] = (
                            value[:2000] + "...[TRUNCATED]"
                        )
                    else:
                        report["batch_1"][key] = value

                # Inspect metadata JSON without dumping the entire payload.
                metadata_value = batch_data.get("metadata_json")
                if metadata_value:
                    try:
                        metadata = json.loads(metadata_value)
                        report["payload_inspection"]["metadata_valid_json"] = True
                        report["payload_inspection"]["metadata_keys"] = (
                            list(metadata.keys())
                            if isinstance(metadata, dict) else []
                        )

                        raw = metadata.get("raw_response_json")
                        if isinstance(raw, str):
                            try:
                                raw = json.loads(raw)
                            except Exception:
                                pass

                        if isinstance(raw, dict):
                            marketwatch = raw.get("marketwatch")
                            report["payload_inspection"]["raw_response_keys"] = (
                                list(raw.keys())
                            )
                            report["payload_inspection"]["marketwatch_type"] = (
                                type(marketwatch).__name__
                            )
                            report["payload_inspection"]["marketwatch_count"] = (
                                len(marketwatch)
                                if isinstance(marketwatch, list) else None
                            )
                            report["payload_inspection"]["sample_record"] = (
                                marketwatch[0]
                                if isinstance(marketwatch, list)
                                and marketwatch else None
                            )
                        else:
                            report["payload_inspection"]["raw_response_type"] = (
                                type(raw).__name__
                            )
                    except Exception as exc:
                        report["payload_inspection"] = {
                            "metadata_valid_json": False,
                            "error": str(exc)
                        }

        # Check duplicate and missing records for the 13 rejected IDs.
        ids = [
            "36416491029266571", "17880257387458062",
            "29823003612377000", "29884261753438378",
            "66220730726109607", "44215112373339904",
            "36952679871949516", "32182002841162942",
            "6669895329401799", "45928267225042656",
            "15519769256883158", "27849713918268133",
            "45333947259496713"
        ]

        record_info = report["tables"].get("market_data_records", {})
        columns = [
            c["name"] for c in record_info.get("columns", [])
        ]

        if record_info.get("exists"):
            id_columns = [
                c for c in columns
                if "instrument_id" in c.lower()
            ]

            for col in id_columns:
                rows = con.execute(
                    f"SELECT CAST({qi(col)} AS TEXT) AS instrument_id, "
                    f"COUNT(*) AS n FROM market_data_records "
                    f"WHERE CAST({qi(col)} AS TEXT) IN "
                    f"({','.join('?' for _ in ids)}) "
                    f"GROUP BY {qi(col)}",
                    ids
                ).fetchall()

                report["replay_readiness"][col] = [
                    dict(r) for r in rows
                ]

        # Triggers may affect replay behavior.
        triggers = con.execute("""
            SELECT name, tbl_name, sql
            FROM sqlite_master
            WHERE type='trigger'
            ORDER BY tbl_name, name
        """).fetchall()

        report["triggers"] = [dict(r) for r in triggers]

        report["database_sha256_after_read"] = sha256(db)
        report["database_file_unchanged"] = (
            report["database_sha256_before"]
            == report["database_sha256_after_read"]
        )
        report["status"] = (
            "PASS_READ_ONLY_PREFLIGHT"
            if report["database_file_unchanged"]
            else "FAIL_DATABASE_HASH_CHANGED"
        )

    finally:
        con.close()

    out = (
        db.parent.parent / "PROJECT_CONTROL" /
        "DB_AUDITS"
    )
    out.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = out / f"DB03F_REPLAY_PREFLIGHT_{stamp}.json"

    with open(output, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(json.dumps({
        "package": "DB-03F",
        "status": report["status"],
        "database_file_unchanged": report.get(
            "database_file_unchanged"
        ),
        "market_data_records": report["tables"].get(
            "market_data_records", {}
        ).get("row_count"),
        "market_data_batches": report["tables"].get(
            "market_data_batches", {}
        ).get("row_count"),
        "payload_inspection": report.get("payload_inspection"),
        "report_file": str(output)
    }, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
