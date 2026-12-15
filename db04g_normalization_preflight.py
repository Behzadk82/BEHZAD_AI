import sqlite3, json, hashlib
from pathlib import Path
from collections import Counter
from datetime import datetime

DB = Path("database/behzad_ai.sqlite3")
OUT = Path("PROJECT_CONTROL/DB_AUDITS/DB04G_NORMALIZATION_PREFLIGHT.json")
BATCH = 3

def parse(v):
    try:
        return json.loads(v) if isinstance(v, str) else v
    except Exception:
        return None

def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def first(row, keys):
    for k in keys:
        v = row.get(k)
        if v is not None and str(v).strip() not in ("", "0", "False", "None"):
            return v
    return None

def main():
    before = digest(DB)
    c = sqlite3.connect(str(DB))
    c.row_factory = sqlite3.Row

    records = c.execute("""
        SELECT record_id, instrument_id, symbol, dataset_type,
               observation_time, received_at, raw_json,
               normalized_json, quality_status
        FROM market_data_records
        WHERE batch_id=?
        ORDER BY record_id
    """, (BATCH,)).fetchall()

    key_counts = Counter()
    value_samples = {}
    dataset_counts = Counter()
    normalized_counts = Counter()
    date_candidates = Counter()
    time_candidates = Counter()
    field_types = {}
    malformed = []
    missing_raw = 0
    missing_symbol = 0
    missing_id = 0
    date_key_names = (
        "dEven", "source_date", "date", "tradeDate",
        "交易日期", "dateTime", "trade_date"
    )
    time_key_names = (
        "hEven", "source_time", "time", "tradeTime",
        "trade_time"
    )

    for r in records:
        raw = parse(r["raw_json"])
        normalized = parse(r["normalized_json"])

        if not isinstance(raw, dict):
            missing_raw += 1
            malformed.append(r["record_id"])
            continue

        dataset_counts[r["dataset_type"]] += 1
        normalized_counts[
            "empty" if not isinstance(normalized, dict) or not normalized
            else "nonempty"
        ] += 1

        if not r["symbol"]:
            missing_symbol += 1
        if not r["instrument_id"]:
            missing_id += 1

        for k, v in raw.items():
            key_counts[k] += 1
            field_types.setdefault(k, Counter())[type(v).__name__] += 1
            if k not in value_samples and v is not None:
                value_samples[k] = []
            if v is not None and len(value_samples.get(k, [])) < 8:
                value_samples[k].append(v)

        for k in date_key_names:
            if k in raw:
                date_candidates[f"{k}={raw[k]}"] += 1

        for k in time_key_names:
            if k in raw:
                time_candidates[f"{k}={raw[k]}"] += 1

    issues = c.execute("""
        SELECT issue_code, severity, field_name,
               COUNT(*) AS count,
               SUM(CASE WHEN resolved_at IS NULL THEN 1 ELSE 0 END) AS open_count
        FROM market_data_quality_issues
        WHERE batch_id=?
        GROUP BY issue_code, severity, field_name
        ORDER BY issue_code, severity, field_name
    """, (BATCH,)).fetchall()

    source_status = None
    if c.execute("""
        SELECT 1 FROM sqlite_master
        WHERE type='table' AND name='market_data_source_status'
    """).fetchone():
        source_status = [
            dict(x) for x in c.execute(
                "SELECT * FROM market_data_source_status"
            )
        ]

    batch = dict(c.execute(
        "SELECT * FROM market_data_batches WHERE batch_id=?",
        (BATCH,)
    ).fetchone())

    integrity = c.execute("PRAGMA integrity_check").fetchone()[0]
    fk = len(c.execute("PRAGMA foreign_key_check").fetchall())
    after = digest(DB)

    report = {
        "package": "DB-04G",
        "generated_at": datetime.now().astimezone().isoformat(),
        "mode": "read_only",
        "batch": batch,
        "record_count": len(records),
        "dataset_counts": dict(dataset_counts),
        "normalized_status_counts": dict(normalized_counts),
        "missing_raw_records": missing_raw,
        "malformed_raw_record_ids": malformed[:100],
        "missing_symbol_records": missing_symbol,
        "missing_instrument_id_records": missing_id,
        "raw_field_coverage": dict(key_counts),
        "raw_field_types": {
            k: dict(v) for k, v in field_types.items()
        },
        "raw_value_samples": value_samples,
        "date_field_candidates": dict(date_candidates),
        "time_field_candidates": dict(time_candidates),
        "quality_issue_distribution": [dict(x) for x in issues],
        "source_status": source_status,
        "integrity_check": integrity,
        "foreign_key_violations": fk,
        "database_sha256_before": before,
        "database_sha256_after": after,
        "database_unchanged": before == after,
        "database_writes": 0,
        "schema_changes": 0,
        "network_requests": 0
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8"
    )
    c.close()

    print("PACKAGE: DB-04G")
    print("STATUS: PASS_READ_ONLY")
    print("RECORDS:", len(records))
    print("NORMALIZED_EMPTY:", normalized_counts["empty"])
    print("NORMALIZED_NONEMPTY:", normalized_counts["nonempty"])
    print("MISSING_RAW:", missing_raw)
    print("MISSING_SYMBOL:", missing_symbol)
    print("DATE_KEYS:", len(date_candidates))
    print("TIME_KEYS:", len(time_candidates))
    print("QUALITY_ISSUE_GROUPS:", len(issues))
    print("INTEGRITY:", integrity)
    print("REPORT:", OUT)
    print("DATABASE_CHANGED:", before != after)

if __name__ == "__main__":
    main()
