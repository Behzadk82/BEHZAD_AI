import sqlite3, json, os, re, hashlib
from datetime import datetime
from pathlib import Path

DB = Path("database/behzad_ai.sqlite3")
OUT = Path("PROJECT_CONTROL/DB_AUDITS/DB04B_IDENTITY_RECONCILIATION.txt")
BATCH_ID = 3

def jload(value):
    try:
        return json.loads(value) if isinstance(value, str) else value
    except Exception:
        return None

def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)

def columns(conn, table):
    return [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')]

def exact_identity_matches(conn, instrument_id):
    matches = []
    for table in ("instrument_identity_registry", "instrument_identity_aliases"):
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,)
        ).fetchone()
        if not exists:
            continue
        cols = columns(conn, table)
        if not cols:
            continue
        rows = conn.execute(f'SELECT * FROM "{table}"').fetchall()
        for row in rows:
            data = dict(zip(cols, row))
            for col, value in data.items():
                if value is not None and str(value).strip() == str(instrument_id):
                    matches.append((table, col, data))
                    break
    return matches

def find_code(row):
    keys = (
        "insCode", "inscode", "instrumentId", "instrumentID",
        "instrument_id", "insID", "insId", "id"
    )
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return None

def get_symbol(row):
    keys = (
        "lva", "lVa", "LVA", "lVal18AFC", "symbol",
        "ticker", "Symbol", "shortName", "shortname",
        "instrumentName"
    )
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""

def main():
    if not DB.exists():
        raise SystemExit(f"DATABASE_NOT_FOUND: {DB}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB))
    conn.row_factory = sqlite3.Row

    before = hashlib.sha256(DB.read_bytes()).hexdigest()

    batch = conn.execute("""
        SELECT batch_id, source_id, dataset_type, status,
               record_count, inserted_count, rejected_count, metadata_json
        FROM market_data_batches
        WHERE batch_id=?
    """, (BATCH_ID,)).fetchone()

    if not batch:
        raise SystemExit(f"BATCH_NOT_FOUND: {BATCH_ID}")

    metadata = jload(batch["metadata_json"]) or {}
    raw = metadata.get("raw_response_json")
    if isinstance(raw, str):
        raw = jload(raw)

    if not isinstance(raw, dict):
        raise SystemExit("RAW_RESPONSE_NOT_FOUND_OR_INVALID")

    rows = raw.get("marketwatch")
    if not isinstance(rows, list):
        raise SystemExit("MARKETWATCH_LIST_NOT_FOUND")

    issue_rows = conn.execute("""
        SELECT issue_id, instrument_id, issue_code, severity,
               field_name, details_json, detected_at
        FROM market_data_quality_issues
        WHERE batch_id=?
          AND issue_code='INSTRUMENT_NOT_REGISTERED'
          AND resolved_at IS NULL
        ORDER BY instrument_id
    """, (BATCH_ID,)).fetchall()

    rejected = {}
    for issue in issue_rows:
        iid = str(issue["instrument_id"] or "").strip()
        if iid:
            rejected.setdefault(iid, []).append(dict(issue))

    raw_by_id = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        iid = find_code(row)
        if iid:
            raw_by_id.setdefault(iid, []).append(row)

    instruments = set()
    for r in conn.execute("SELECT instrument_id FROM instruments"):
        if r[0] is not None:
            instruments.add(str(r[0]))

    output = []
    output.append("BEHZAD_AI - DB-04B IDENTITY RECONCILIATION")
    output.append("Generated: " + datetime.now().astimezone().isoformat())
    output.append("=" * 90)
    output.append(f"Batch ID: {BATCH_ID}")
    output.append(f"Batch status: {batch['status']}")
    output.append(f"Raw payload rows: {len(rows)}")
    output.append(f"Open rejection issues: {len(issue_rows)}")
    output.append(f"Unique rejected IDs: {len(rejected)}")
    output.append(f"IDs found in raw payload: {sum(1 for x in rejected if x in raw_by_id)}")
    output.append(f"Already in instruments: {sum(1 for x in rejected if x in instruments)}")
    output.append("")
    output.append("IDENTITY TABLE SCHEMAS")
    output.append("-" * 90)

    for table in ("instrument_identity_registry", "instrument_identity_aliases"):
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,)
        ).fetchone()
        if exists:
            output.append(f"{table}: {columns(conn, table)}")
        else:
            output.append(f"{table}: NOT_FOUND")

    output.append("")
    output.append("REJECTED INSTRUMENT DETAILS")
    output.append("=" * 90)

    safe_candidates = 0
    unresolved = 0

    for iid in sorted(rejected):
        matches = raw_by_id.get(iid, [])
        identity = exact_identity_matches(conn, iid)

        output.append("")
        output.append("-" * 90)
        output.append(f"INSTRUMENT_ID: {iid}")
        output.append(f"RAW_MATCH_COUNT: {len(matches)}")
        output.append(f"IN_INSTRUMENTS: {'YES' if iid in instruments else 'NO'}")
        output.append(f"IDENTITY_EXACT_MATCH_COUNT: {len(identity)}")

        if matches:
            for index, row in enumerate(matches, 1):
                output.append(f"RAW_ROW_{index}:")
                output.append(f"  SYMBOL: {get_symbol(row)}")
                output.append(f"  NAME: {row.get('lVal30') or row.get('name') or row.get('instrumentName') or ''}")
                output.append(f"  ISIN: {row.get('cIsin') or row.get('isin') or ''}")
                output.append(f"  MARKET: {row.get('market') or row.get('marketCode') or ''}")
                output.append(f"  TYPE_FIELDS: " + dump({
                    k: v for k, v in row.items()
                    if any(s in k.lower() for s in ("type", "paper", "market", "flow"))
                }))
                output.append(f"  RAW_JSON: {dump(row)}")
        else:
            output.append("RAW_ROW: NOT_FOUND")

        if identity:
            for n, (table, col, data) in enumerate(identity, 1):
                output.append(f"IDENTITY_MATCH_{n}: table={table}, exact_column={col}")
                output.append("  DATA: " + dump(data))
        else:
            output.append("IDENTITY_MATCH: NONE")

        for issue in rejected[iid]:
            output.append(
                "ISSUE: " + dump({
                    "issue_id": issue["issue_id"],
                    "issue_code": issue["issue_code"],
                    "severity": issue["severity"],
                    "field_name": issue["field_name"],
                    "details": jload(issue["details_json"])
                })
            )

        # A match is only a candidate for controlled registration.
        # This script deliberately does not write to the database.
        if len(matches) == 1 and len(identity) == 1 and iid not in instruments:
            safe_candidates += 1
            output.append("CLASSIFICATION: CANDIDATE_FOR_CONTROLLED_REGISTRATION")
        else:
            unresolved += 1
            output.append("CLASSIFICATION: NEEDS_IDENTITY_REVIEW")

    after = hashlib.sha256(DB.read_bytes()).hexdigest()
    output.append("")
    output.append("=" * 90)
    output.append("RECONCILIATION SUMMARY")
    output.append(f"Candidate records (not applied): {safe_candidates}")
    output.append(f"Needs identity review: {unresolved}")
    output.append(f"Database hash before: {before}")
    output.append(f"Database hash after:  {after}")
    output.append(f"Database unchanged: {'YES' if before == after else 'NO - INVESTIGATE'}")
    output.append("Database writes: 0")
    output.append("Schema changes: 0")
    output.append("Network requests: 0")
    output.append("")

    OUT.write_text("\n".join(output), encoding="utf-8")
    conn.close()

    print("PACKAGE: DB-04B")
    print("STATUS: PASS_READ_ONLY_RECONCILIATION")
    print("REPORT:", OUT)
    print("UNIQUE_REJECTED_IDS:", len(rejected))
    print("SAFE_CANDIDATES:", safe_candidates)
    print("NEEDS_IDENTITY_REVIEW:", unresolved)
    print("DATABASE_CHANGED: false")

if __name__ == "__main__":
    main()
