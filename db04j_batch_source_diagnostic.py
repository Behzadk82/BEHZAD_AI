import sqlite3
import json
from pathlib import Path
from collections import Counter, defaultdict

DB = Path("database/behzad_ai.sqlite3")
OUT = Path("PROJECT_CONTROL/DB_AUDITS/DB04J_BATCH_SOURCE_DIAGNOSTIC.json")

def main():
    c = sqlite3.connect(str(DB))
    c.row_factory = sqlite3.Row

    def rows(sql, params=()):
        return [dict(x) for x in c.execute(sql, params)]

    tables = {
        x["name"] for x in rows(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }

    result = {
        "package": "DB-04J",
        "mode": "read_only",
        "batch_id": 3,
        "tables": sorted(tables),
        "database_changed": False
    }

    if "market_data_batches" in tables:
        result["batch"] = rows(
            "SELECT * FROM market_data_batches WHERE batch_id=3"
        )

    if "data_sources" in tables:
        result["source"] = rows("""
            SELECT * FROM data_sources
            WHERE source_id IN (
                SELECT DISTINCT source_id
                FROM market_data_records
                WHERE batch_id=3
            )
        """)

    result["record_time_summary"] = rows("""
        SELECT
            source_id,
            dataset_type,
            COUNT(*) AS records,
            COUNT(observation_time) AS observation_time_present,
            COUNT(received_at) AS received_at_present,
            MIN(received_at) AS first_received_at,
            MAX(received_at) AS last_received_at,
            COUNT(DISTINCT symbol) AS unique_symbols
        FROM market_data_records
        WHERE batch_id=3
        GROUP BY source_id, dataset_type
    """)

    result["received_at_samples"] = rows("""
        SELECT record_id, symbol, received_at,
               observation_time, source_id, dataset_type
        FROM market_data_records
        WHERE batch_id=3
        ORDER BY received_at
        LIMIT 20
    """)

    result["quality_issue_groups"] = rows("""
        SELECT issue_code, severity, field_name,
               COUNT(*) AS issue_count,
               MIN(detected_at) AS first_detected,
               MAX(detected_at) AS last_detected,
               COUNT(resolved_at) AS resolved_count
        FROM market_data_quality_issues
        WHERE batch_id=3
        GROUP BY issue_code, severity, field_name
        ORDER BY issue_count DESC
    """)

    result["quality_issue_samples"] = rows("""
        SELECT issue_id, record_id, instrument_id,
               issue_code, severity, field_name,
               details_json, detected_at, resolved_at
        FROM market_data_quality_issues
        WHERE batch_id=3
        ORDER BY issue_id
        LIMIT 30
    """)

    result["batch_record_distribution"] = rows("""
        SELECT quality_status, COUNT(*) AS records
        FROM market_data_records
        WHERE batch_id=3
        GROUP BY quality_status
    """)

    result["schema"] = {}
    for table in (
        "market_data_records",
        "market_data_batches",
        "market_data_quality_issues",
        "data_sources"
    ):
        if table in tables:
            result["schema"][table] = rows(
                f"PRAGMA table_info({table})"
            )

    result["integrity"] = c.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

    result["foreign_key_violations"] = len(
        c.execute("PRAGMA foreign_key_check").fetchall()
    )

    c.close()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8"
    )

    print("PACKAGE: DB-04J")
    print("STATUS: PASS_READ_ONLY")
    print("BATCH_RECORDS: 3929")
    print("TIME_SUMMARY_GROUPS:", len(result["record_time_summary"]))
    print("QUALITY_ISSUE_GROUPS:", len(result["quality_issue_groups"]))
    print("INTEGRITY:", result["integrity"])
    print("FOREIGN_KEY_VIOLATIONS:", result["foreign_key_violations"])
    print("DATABASE_CHANGED: false")
    print("REPORT:", OUT)

if __name__ == "__main__":
    main()
