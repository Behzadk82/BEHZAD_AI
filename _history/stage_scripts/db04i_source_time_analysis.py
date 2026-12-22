import sqlite3
import json
import re
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone

DB = Path("database/behzad_ai.sqlite3")
OUT = Path("PROJECT_CONTROL/DB_AUDITS/DB04I_SOURCE_TIME_ANALYSIS.json")

DATE_RE = re.compile(
    r"date|day|روز|تاریخ|تاريخ|trade.?date|business.?date|"
    r"jdate|shamsi|jalali|gregorian|datetime",
    re.I
)

TIME_RE = re.compile(
    r"time|hour|minute|second|زمان|ساعت|دقیقه|ثانیه|"
    r"trade.?time|server.?time|timestamp|h_even",
    re.I
)

def parse(value):
    try:
        return json.loads(value) if isinstance(value, str) else value
    except Exception:
        return None

def main():
    if not DB.exists():
        raise SystemExit("DATABASE_NOT_FOUND")

    c = sqlite3.connect(str(DB))
    c.row_factory = sqlite3.Row

    tables = {
        r["name"] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }

    required = {
        "market_data_records",
        "market_data_quality_issues"
    }

    missing = required - tables
    if missing:
        c.close()
        raise SystemExit("MISSING_TABLES: " + ",".join(sorted(missing)))

    rows = c.execute("""
        SELECT record_id, instrument_id, symbol, dataset_type,
               observation_time, received_at, source_id,
               raw_json, normalized_json, quality_status, batch_id
        FROM market_data_records
        WHERE batch_id = 3
        ORDER BY record_id
    """).fetchall()

    key_counts = Counter()
    key_types = defaultdict(Counter)
    key_samples = defaultdict(list)
    date_values = defaultdict(Counter)
    time_values = defaultdict(Counter)

    normalized_count = 0
    empty_normalized = 0
    invalid_raw = 0
    null_observation = 0
    metadata_count = 0
    date_records = 0
    time_records = 0

    for r in rows:
        raw = parse(r["raw_json"])
        norm = parse(r["normalized_json"])

        if r["observation_time"] is None:
            null_observation += 1

        if isinstance(norm, dict) and norm:
            normalized_count += 1
            if "_source_metadata" in norm:
                metadata_count += 1
        else:
            empty_normalized += 1

        if not isinstance(raw, dict):
            invalid_raw += 1
            continue

        has_date = False
        has_time = False

        for key, value in raw.items():
            key = str(key)
            key_counts[key] += 1
            key_types[key][type(value).__name__] += 1

            if len(key_samples[key]) < 5:
                key_samples[key].append(str(value)[:120])

            if DATE_RE.search(key):
                has_date = True
                date_values[key][str(value)[:120]] += 1

            if TIME_RE.search(key):
                has_time = True
                time_values[key][str(value)[:120]] += 1

        date_records += int(has_date)
        time_records += int(has_time)

    issue_groups = []

    issue_columns = {
        r["name"] for r in c.execute(
            "PRAGMA table_info(market_data_quality_issues)"
        )
    }

    if {"issue_code", "severity"} <= issue_columns:
        where = "WHERE batch_id=3"
        if "resolved_at" in issue_columns:
            where += " AND resolved_at IS NULL"

        issue_groups = [
            dict(r) for r in c.execute(f"""
                SELECT issue_code, severity, COUNT(*) AS count
                FROM market_data_quality_issues
                {where}
                GROUP BY issue_code, severity
                ORDER BY count DESC
            """)
        ]

    report = {
        "package": "DB-04I",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "read_only",
        "batch_id": 3,
        "record_count": len(rows),
        "normalized_nonempty": normalized_count,
        "normalized_empty": empty_normalized,
        "records_with_source_metadata": metadata_count,
        "invalid_raw_json_records": invalid_raw,
        "null_observation_time": null_observation,
        "records_with_date_like_keys": date_records,
        "records_with_time_like_keys": time_records,
        "date_key_details": {
            key: {
                "count": sum(values.values()),
                "samples": [
                    {"value": value, "count": count}
                    for value, count in values.most_common(10)
                ]
            }
            for key, values in date_values.items()
        },
        "time_key_details": {
            key: {
                "count": sum(values.values()),
                "samples": [
                    {"value": value, "count": count}
                    for value, count in values.most_common(10)
                ]
            }
            for key, values in time_values.items()
        },
        "all_raw_key_details": {
            key: {
                "count": count,
                "types": dict(key_types[key]),
                "samples": key_samples[key]
            }
            for key, count in key_counts.items()
        },
        "open_quality_issue_groups": issue_groups,
        "date_inferred": False,
        "time_inferred": False,
        "observation_time_modified": False,
        "database_changed": False
    }

    integrity = c.execute("PRAGMA integrity_check").fetchone()[0]
    fk = c.execute("PRAGMA foreign_key_check").fetchall()
    c.close()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("PACKAGE: DB-04I")
    print("STATUS:", "PASS_READ_ONLY" if integrity == "ok" and not fk else "FAILED")
    print("BATCH_RECORDS:", len(rows))
    print("NORMALIZED_NONEMPTY:", normalized_count)
    print("NORMALIZED_EMPTY:", empty_normalized)
    print("NULL_OBSERVATION_TIME:", null_observation)
    print("DATE_KEY_RECORDS:", date_records)
    print("TIME_KEY_RECORDS:", time_records)
    print("OPEN_QUALITY_GROUPS:", len(issue_groups))
    print("INTEGRITY:", integrity)
    print("FOREIGN_KEY_VIOLATIONS:", len(fk))
    print("DATABASE_CHANGED: false")
    print("REPORT:", OUT)

if __name__ == "__main__":
    main()
