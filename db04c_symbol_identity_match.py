import sqlite3, json, hashlib, re
from pathlib import Path
from datetime import datetime

DB = Path("database/behzad_ai.sqlite3")
OUT = Path("PROJECT_CONTROL/DB_AUDITS/DB04C_SYMBOL_IDENTITY_MATCH.txt")
BATCH = 3

def norm(v):
    if v is None:
        return ""
    s = str(v).strip()
    s = s.replace("ي", "ی").replace("ك", "ک")
    s = re.sub(r"\s+", "", s)
    return s

def parse(v):
    try:
        return json.loads(v) if isinstance(v, str) else v
    except Exception:
        return None

def tables(c):
    return [r[0] for r in c.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )]

def cols(c, t):
    return [r[1] for r in c.execute(f'PRAGMA table_info("{t}")')]

def rows(c, t):
    cs = cols(c, t)
    return [dict(zip(cs, r)) for r in c.execute(f'SELECT * FROM "{t}"')]

def get_id(r):
    for k in ("insCode","inscode","instrumentId","instrumentID",
              "instrument_id","insID","insId","id"):
        if r.get(k) is not None and str(r[k]).strip():
            return str(r[k]).strip()
    return ""

def get_symbol(r):
    for k in ("lva","lVa","LVA","lVal18AFC","symbol","ticker",
              "Symbol","shortName","shortname","instrumentName"):
        if r.get(k) is not None and str(r[k]).strip():
            return str(r[k]).strip()
    return ""

def main():
    if not DB.exists():
        raise SystemExit("DATABASE_NOT_FOUND")

    c = sqlite3.connect(str(DB))
    c.row_factory = sqlite3.Row
    before = hashlib.sha256(DB.read_bytes()).hexdigest()

    batch = c.execute(
        "SELECT metadata_json FROM market_data_batches WHERE batch_id=?",
        (BATCH,)
    ).fetchone()
    if not batch:
        raise SystemExit("BATCH_NOT_FOUND")

    meta = parse(batch[0]) or {}
    raw = parse(meta.get("raw_response_json"))
    if not isinstance(raw, dict):
        raise SystemExit("RAW_PAYLOAD_INVALID")

    raw_rows = raw.get("marketwatch")
    if not isinstance(raw_rows, list):
        raise SystemExit("MARKETWATCH_NOT_FOUND")

    issues = c.execute("""
        SELECT DISTINCT instrument_id
        FROM market_data_quality_issues
        WHERE batch_id=?
          AND issue_code='INSTRUMENT_NOT_REGISTERED'
          AND resolved_at IS NULL
          AND instrument_id IS NOT NULL
    """, (BATCH,)).fetchall()
    rejected = {str(r[0]).strip() for r in issues}

    raw_map = {}
    for r in raw_rows:
        if isinstance(r, dict):
            iid = get_id(r)
            if iid:
                raw_map.setdefault(iid, r)

    all_tables = tables(c)
    identity_tables = [
        t for t in ("instruments", "instrument_identity_registry",
                    "instrument_identity_aliases", "company_identity_registry")
        if t in all_tables
    ]

    table_data = {}
    for t in identity_tables:
        table_data[t] = rows(c, t)

    out = [
        "BEHZAD_AI DB-04C SYMBOL IDENTITY MATCH",
        "Generated: " + datetime.now().astimezone().isoformat(),
        "=" * 90,
        f"Rejected IDs: {len(rejected)}",
        f"Raw payload rows: {len(raw_rows)}",
        f"Identity tables: {identity_tables}",
        ""
    ]

    exact_count = 0
    ambiguous_count = 0
    no_match_count = 0

    for iid in sorted(rejected):
        rr = raw_map.get(iid, {})
        symbol = get_symbol(rr)
        ns = norm(symbol)
        matches = []

        for t, records in table_data.items():
            for record in records:
                for key, value in record.items():
                    if value is None:
                        continue
                    if norm(value) == ns and ns:
                        matches.append({
                            "table": t,
                            "matched_column": key,
                            "record": record
                        })
                        break

        unique = {}
        for m in matches:
            unique[(m["table"], dump_key(m["record"]))] = m
        matches = list(unique.values())

        out.extend([
            "-" * 90,
            f"INSTRUMENT_ID: {iid}",
            f"SOURCE_SYMBOL: {symbol}",
            f"SOURCE_NAME: {rr.get('lVal30') or rr.get('name') or ''}",
            f"SOURCE_ISIN: {rr.get('cIsin') or rr.get('isin') or ''}",
            f"EXACT_SYMBOL_MATCHES: {len(matches)}"
        ])

        if len(matches) == 1:
            exact_count += 1
            out.append("CLASSIFICATION: SINGLE_SYMBOL_MATCH_REQUIRES_ID_VERIFICATION")
        elif len(matches) > 1:
            ambiguous_count += 1
            out.append("CLASSIFICATION: AMBIGUOUS_SYMBOL_MATCH")
        else:
            no_match_count += 1
            out.append("CLASSIFICATION: NO_SYMBOL_MATCH")

        for n, m in enumerate(matches, 1):
            out.append(f"MATCH_{n}_TABLE: {m['table']}")
            out.append(f"MATCH_{n}_COLUMN: {m['matched_column']}")
            out.append("MATCH_RECORD: " + json.dumps(
                m["record"], ensure_ascii=False, default=str
            ))

        out.append("SOURCE_RAW: " + json.dumps(
            rr, ensure_ascii=False, default=str
        ))

    after = hashlib.sha256(DB.read_bytes()).hexdigest()
    out.extend([
        "",
        "=" * 90,
        "SUMMARY",
        f"SINGLE_MATCHES: {exact_count}",
        f"AMBIGUOUS_MATCHES: {ambiguous_count}",
        f"NO_MATCHES: {no_match_count}",
        f"DB_HASH_BEFORE: {before}",
        f"DB_HASH_AFTER: {after}",
        f"DB_UNCHANGED: {before == after}",
        "DATABASE_WRITES: 0",
        "SCHEMA_CHANGES: 0",
        "NETWORK_REQUESTS: 0"
    ])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(out), encoding="utf-8")
    c.close()

    print("PACKAGE: DB-04C")
    print("STATUS: PASS_READ_ONLY")
    print("REPORT:", OUT)
    print("SINGLE_MATCHES:", exact_count)
    print("AMBIGUOUS_MATCHES:", ambiguous_count)
    print("NO_MATCHES:", no_match_count)
    print("DATABASE_CHANGED: false")

def dump_key(record):
    return json.dumps(record, sort_keys=True, ensure_ascii=False, default=str)

if __name__ == "__main__":
    main()
