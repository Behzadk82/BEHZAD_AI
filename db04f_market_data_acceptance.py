import sqlite3, json, hashlib
from pathlib import Path
from datetime import datetime

DB = Path("database/behzad_ai.sqlite3")
OUT = Path("PROJECT_CONTROL/DB_AUDITS/DB04F_MARKET_DATA_ACCEPTANCE.json")

def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def parse(value):
    try:
        return json.loads(value) if isinstance(value, str) else value
    except Exception:
        return None

def main():
    if not DB.exists():
        raise SystemExit("DATABASE_NOT_FOUND")

    before = digest(DB)
    c = sqlite3.connect(str(DB))
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")

    tables = {r[0] for r in c.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    required = {
        "instruments", "market_data_records",
        "market_data_batches", "market_data_quality_issues"
    }
    if not required.issubset(tables):
        raise SystemExit("REQUIRED_TABLES_MISSING")

    batch = c.execute(
        "SELECT * FROM market_data_batches WHERE batch_id=3"
    ).fetchone()
    if not batch:
        raise SystemExit("BATCH_3_NOT_FOUND")

    records = c.execute("""
        SELECT record_id, instrument_id, symbol, dataset_type,
               observation_time, received_at, source_id,
               raw_json, normalized_json, content_hash,
               quality_status, batch_id
        FROM market_data_records
        WHERE batch_id=3
    """).fetchall()

    missing_instrument = c.execute("""
        SELECT COUNT(*)
        FROM market_data_records r
        LEFT JOIN instruments i ON i.instrument_id=r.instrument_id
        WHERE r.batch_id=3 AND i.instrument_id IS NULL
    """).fetchone()[0]

    duplicate_hashes = c.execute("""
        SELECT COUNT(*) FROM (
            SELECT content_hash
            FROM market_data_records
            WHERE batch_id=3
            GROUP BY content_hash
            HAVING COUNT(*) > 1
        )
    """).fetchone()[0]

    open_issues = c.execute("""
        SELECT issue_code, severity, COUNT(*) AS count
        FROM market_data_quality_issues
        WHERE batch_id=3 AND resolved_at IS NULL
        GROUP BY issue_code, severity
        ORDER BY issue_code, severity
    """).fetchall()

    all_issues = c.execute("""
        SELECT issue_code, severity, COUNT(*) AS count,
               SUM(CASE WHEN resolved_at IS NULL THEN 1 ELSE 0 END) AS open_count
        FROM market_data_quality_issues
        WHERE batch_id=3
        GROUP BY issue_code, severity
        ORDER BY issue_code, severity
    """).fetchall()

    raw_empty = 0
    normalized_empty = 0
    null_observation = 0
    missing_symbol = 0
    raw_key_counts = {}
    normalized_key_counts = {}
    raw_date_values = {}
    raw_time_values = {}
    quality_counts = {}

    for r in records:
        raw = parse(r["raw_json"])
        normalized = parse(r["normalized_json"])

        if not isinstance(raw, dict) or not raw:
            raw_empty += 1
        else:
            for k, v in raw.items():
                raw_key_counts[k] = raw_key_counts.get(k, 0) + 1
                if k in ("dEven", "source_date", "date", "tradeDate"):
                    raw_date_values[str(v)] = raw_date_values.get(str(v), 0) + 1
                if k in ("hEven", "source_time", "time", "tradeTime"):
                    raw_time_values[str(v)] = raw_time_values.get(str(v), 0) + 1

        if not isinstance(normalized, dict) or not normalized:
            normalized_empty += 1
        else:
            for k in normalized:
                normalized_key_counts[k] = normalized_key_counts.get(k, 0) + 1

        if not r["observation_time"]:
            null_observation += 1
        if not r["symbol"]:
            missing_symbol += 1

        q = r["quality_status"] or "NULL"
        quality_counts[q] = quality_counts.get(q, 0) + 1

    instrument_count = c.execute(
        "SELECT COUNT(*) FROM instruments"
    ).fetchone()[0]

    batch_total = c.execute("""
        SELECT COUNT(*) FROM market_data_records WHERE batch_id=3
    """).fetchone()[0]

    dataset_counts = [
        dict(r) for r in c.execute("""
            SELECT dataset_type, COUNT(*) AS count
            FROM market_data_records
            GROUP BY dataset_type
            ORDER BY dataset_type
        """)
    ]

    batch_report = dict(batch)
    batch_report["metadata_json"] = {
        "stored": bool(batch["metadata_json"]),
        "length": len(batch["metadata_json"] or "")
    }

    integrity = c.execute("PRAGMA integrity_check").fetchone()[0]
    fk_violations = len(c.execute("PRAGMA foreign_key_check").fetchall())

    report = {
        "package": "DB-04F",
        "generated_at": datetime.now().astimezone().isoformat(),
        "mode": "read_only_acceptance",
        "database": str(DB),
        "database_sha256_before": before,
        "batch_3": batch_report,
        "batch_3_record_count_actual": batch_total,
        "instruments_total": instrument_count,
        "records_without_registered_instrument": missing_instrument,
        "duplicate_content_hash_groups": duplicate_hashes,
        "raw_json_empty_records": raw_empty,
        "normalized_json_empty_records": normalized_empty,
        "observation_time_null_records": null_observation,
        "missing_symbol_records": missing_symbol,
        "quality_status_counts": quality_counts,
        "open_quality_issues": [dict(r) for r in open_issues],
        "all_quality_issues": [dict(r) for r in all_issues],
        "raw_field_coverage": dict(sorted(
            raw_key_counts.items(), key=lambda x: (-x[1], x[0])
        )),
        "normalized_field_coverage": dict(sorted(
            normalized_key_counts.items(), key=lambda x: (-x[1], x[0])
        )),
        "raw_date_value_samples": dict(list(raw_date_values.items())[:30]),
        "raw_time_value_samples": dict(list(raw_time_values.items())[:30]),
        "dataset_counts": dataset_counts,
        "integrity_check": integrity,
        "foreign_key_violations": fk_violations
    }

    after = digest(DB)
    report["database_sha256_after"] = after
    report["database_unchanged"] = before == after
    report["database_writes"] = 0
    report["schema_changes"] = 0
    report["network_requests"] = 0

    checks = {
        "batch_status_completed": batch["status"] == "completed",
        "batch_record_count_matches": batch_total == batch["record_count"],
        "all_records_have_instrument": missing_instrument == 0,
        "no_duplicate_hash_groups": duplicate_hashes == 0,
        "raw_payload_present": raw_empty == 0,
        "all_symbols_present": missing_symbol == 0,
        "integrity_ok": integrity == "ok",
        "foreign_keys_ok": fk_violations == 0,
        "database_unchanged": before == after
    }
    report["acceptance_checks"] = checks
    report["acceptance_passed"] = all(checks.values())

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8"
    )
    c.close()

    print("PACKAGE: DB-04F")
    print("STATUS:", "PASS" if report["acceptance_passed"] else "PARTIAL")
    print("BATCH_3_RECORDS:", batch_total)
    print("UNREGISTERED_RECORDS:", missing_instrument)
    print("RAW_EMPTY:", raw_empty)
    print("NORMALIZED_EMPTY:", normalized_empty)
    print("NULL_OBSERVATION_TIME:", null_observation)
    print("OPEN_QUALITY_ISSUES:", sum(x["count"] for x in open_issues))
    print("INTEGRITY:", integrity)
    print("FOREIGN_KEY_VIOLATIONS:", fk_violations)
    print("REPORT:", OUT)
    print("DATABASE_CHANGED:", before != after)

if __name__ == "__main__":
    main()
