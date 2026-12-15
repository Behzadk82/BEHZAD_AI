import sqlite3, json, hashlib, re
from pathlib import Path
from datetime import datetime

DB = Path("database/behzad_ai.sqlite3")
OUT = Path("PROJECT_CONTROL/DB_AUDITS/DB04D_FULL_IDENTITY_DIAGNOSTIC.txt")
BATCH = 3

def parse(x):
    try:
        return json.loads(x) if isinstance(x, str) else x
    except Exception:
        return None

def norm(x):
    if x is None:
        return ""
    x = str(x).strip().replace("ي", "ی").replace("ك", "ک")
    return re.sub(r"\s+", "", x).casefold()

def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def get_id(r):
    for k in ("insCode","inscode","instrumentId","instrumentID",
              "instrument_id","insID","insId","id"):
        if r.get(k) is not None and str(r[k]).strip():
            return str(r[k]).strip()
    return ""

def main():
    if not DB.exists():
        raise SystemExit("DATABASE_NOT_FOUND")

    before = digest(DB)
    c = sqlite3.connect(str(DB))
    c.row_factory = sqlite3.Row

    tables = {
        r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }

    required = {"market_data_batches", "market_data_quality_issues"}
    if not required.issubset(tables):
        raise SystemExit("REQUIRED_TABLES_MISSING")

    batch = c.execute(
        "SELECT * FROM market_data_batches WHERE batch_id=?", (BATCH,)
    ).fetchone()
    if not batch:
        raise SystemExit("BATCH_NOT_FOUND")

    metadata = parse(batch["metadata_json"]) or {}
    raw = parse(metadata.get("raw_response_json"))
    if not isinstance(raw, dict):
        raise SystemExit("RAW_RESPONSE_INVALID")

    raw_rows = raw.get("marketwatch")
    if not isinstance(raw_rows, list):
        raise SystemExit("MARKETWATCH_LIST_MISSING")

    issue_rows = c.execute("""
        SELECT DISTINCT instrument_id
        FROM market_data_quality_issues
        WHERE batch_id=?
          AND issue_code='INSTRUMENT_NOT_REGISTERED'
          AND resolved_at IS NULL
          AND instrument_id IS NOT NULL
    """, (BATCH,)).fetchall()

    rejected = {str(r[0]).strip() for r in issue_rows}
    raw_map = {}

    for row in raw_rows:
        if isinstance(row, dict):
            iid = get_id(row)
            if iid:
                raw_map.setdefault(iid, row)

    identity_tables = [
        t for t in (
            "instruments",
            "instrument_identity_registry",
            "instrument_identity_aliases",
            "company_identity_registry"
        ) if t in tables
    ]

    table_rows = {}
    schemas = {}
    for table in identity_tables:
        schemas[table] = [
            dict(r) for r in c.execute(f'PRAGMA table_info("{table}")')
        ]
        table_rows[table] = [
            dict(r) for r in c.execute(f'SELECT * FROM "{table}"')
        ]

    out = [
        "BEHZAD_AI DB-04D FULL IDENTITY DIAGNOSTIC",
        "Generated: " + datetime.now().astimezone().isoformat(),
        "=" * 100,
        f"BATCH_ID: {BATCH}",
        f"BATCH_STATUS: {batch['status']}",
        f"BATCH_RECORD_COUNT: {batch['record_count']}",
        f"RAW_PAYLOAD_ROWS: {len(raw_rows)}",
        f"UNIQUE_REJECTED_IDS: {len(rejected)}",
        f"REJECTED_IDS_FOUND_IN_RAW: {len(rejected & set(raw_map))}",
        ""
    ]

    for table in identity_tables:
        out.append("=" * 100)
        out.append(f"TABLE_SCHEMA: {table}")
        for col in schemas[table]:
            out.append(json.dumps(col, ensure_ascii=False, default=str))
        out.append(f"ROW_COUNT: {len(table_rows[table])}")
        out.append("SAMPLE_ROWS:")
        for row in table_rows[table][:3]:
            out.append(json.dumps(row, ensure_ascii=False, default=str))
        out.append("")

    out.append("=" * 100)
    out.append("RAW FIELD INVENTORY")

    field_values = {}
    for iid in sorted(rejected):
        row = raw_map.get(iid, {})
        for key, value in row.items():
            field_values.setdefault(key, [])
            if len(field_values[key]) < 8 and value not in (None, ""):
                field_values[key].append(value)

    for key in sorted(field_values):
        out.append(f"{key}: {json.dumps(field_values[key], ensure_ascii=False, default=str)}")

    out.append("")
    out.append("=" * 100)
    out.append("REJECTED RECORDS AND CROSS-TABLE CANDIDATES")

    for iid in sorted(rejected):
        row = raw_map.get(iid, {})
        out.extend([
            "-" * 100,
            f"INSTRUMENT_ID: {iid}",
            f"RAW_FOUND: {bool(row)}",
            "RAW_RECORD: " + json.dumps(row, ensure_ascii=False, default=str)
        ])

        candidates = []
        values = {
            norm(v) for v in row.values()
            if isinstance(v, (str, int, float)) and norm(v)
        }
        values.add(norm(iid))

        for table in identity_tables:
            for record in table_rows[table]:
                matched = []
                for key, value in record.items():
                    if norm(value) in values and norm(value):
                        matched.append(key)
                if matched:
                    candidates.append({
                        "table": table,
                        "matched_columns": matched,
                        "record": record
                    })

        out.append(f"CROSS_TABLE_CANDIDATE_COUNT: {len(candidates)}")
        for candidate in candidates[:20]:
            out.append(json.dumps(candidate, ensure_ascii=False, default=str))

    after = digest(DB)
    out.extend([
        "",
        "=" * 100,
        "FINAL CONTROL",
        f"DB_SHA256_BEFORE: {before}",
        f"DB_SHA256_AFTER: {after}",
        f"DATABASE_UNCHANGED: {before == after}",
        "DATABASE_WRITES: 0",
        "SCHEMA_CHANGES: 0",
        "NETWORK_REQUESTS: 0"
    ])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(out), encoding="utf-8")
    c.close()

    print("PACKAGE: DB-04D")
    print("STATUS: PASS_READ_ONLY")
    print("REPORT:", OUT)
    print("REJECTED_IDS:", len(rejected))
    print("RAW_MATCHED_IDS:", len(rejected & set(raw_map)))
    print("IDENTITY_TABLES:", len(identity_tables))
    print("DATABASE_CHANGED: false")

if __name__ == "__main__":
    main()
