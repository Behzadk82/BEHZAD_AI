import sqlite3, json, hashlib, argparse, shutil
from pathlib import Path
from datetime import datetime, timezone

DB = Path("database/behzad_ai.sqlite3")
BACKUP_DIR = Path("PROJECT_CONTROL/backups")
REPORT_DIR = Path("PROJECT_CONTROL/DB_AUDITS")
BATCH_ID = 3
SOURCE_ID = "tsetmc_cdn_unofficial"
DATASET = "market_watch_current"

def now():
    return datetime.now(timezone.utc).isoformat()

def js(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, default=str)

def parse(v):
    try:
        return json.loads(v) if isinstance(v, str) else v
    except Exception:
        return None

def sha(v):
    return hashlib.sha256(v.encode("utf-8")).hexdigest()

def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def columns(c, table):
    return {r[1] for r in c.execute(f'PRAGMA table_info("{table}")')}

def pick(row, keys, default=None):
    for k in keys:
        v = row.get(k)
        if v is not None and str(v).strip() not in ("", "0"):
            return str(v).strip()
    return default

def code(row):
    return pick(row, (
        "insCode", "inscode", "instrumentId", "instrumentID",
        "instrument_id", "insID", "insId", "id"
    ))

def symbol(row):
    return pick(row, (
        "lva", "lVa", "LVA", "lVal18AFC", "symbol",
        "ticker", "Symbol", "shortName", "shortname",
        "instrumentName"
    ))

def main(apply):
    if not DB.exists():
        raise RuntimeError(f"DATABASE_NOT_FOUND: {DB}")

    c = sqlite3.connect(str(DB))
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")

    required_tables = {
        "instruments", "market_data_batches",
        "market_data_records", "market_data_quality_issues"
    }
    existing_tables = {
        r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    if not required_tables.issubset(existing_tables):
        raise RuntimeError("REQUIRED_TABLES_MISSING")

    ic = columns(c, "instruments")
    mc = columns(c, "market_data_records")
    bc = columns(c, "market_data_batches")
    qc = columns(c, "market_data_quality_issues")

    required_instrument_cols = {
        "instrument_id", "symbol", "source_id", "fetched_at", "raw_json"
    }
    required_record_cols = {
        "instrument_id", "symbol", "dataset_type", "observation_time",
        "received_at", "source_id", "source_record_id", "raw_json",
        "normalized_json", "content_hash", "quality_status",
        "batch_id"
    }
    if not required_instrument_cols.issubset(ic):
        raise RuntimeError("INSTRUMENT_SCHEMA_MISMATCH")
    if not required_record_cols.issubset(mc):
        raise RuntimeError("MARKET_RECORD_SCHEMA_MISMATCH")
    if not {"batch_id", "metadata_json", "record_count",
            "inserted_count", "rejected_count", "status"}.issubset(bc):
        raise RuntimeError("BATCH_SCHEMA_MISMATCH")
    if not {"batch_id", "instrument_id", "issue_code",
            "resolved_at"}.issubset(qc):
        raise RuntimeError("QUALITY_SCHEMA_MISMATCH")

    batch = c.execute(
        "SELECT * FROM market_data_batches WHERE batch_id=?",
        (BATCH_ID,)
    ).fetchone()
    if not batch:
        raise RuntimeError("BATCH_NOT_FOUND")

    metadata = parse(batch["metadata_json"]) or {}
    raw = parse(metadata.get("raw_response_json"))
    if not isinstance(raw, dict):
        raise RuntimeError("RAW_PAYLOAD_INVALID")

    raw_rows = raw.get("marketwatch")
    if not isinstance(raw_rows, list):
        raise RuntimeError("MARKETWATCH_LIST_INVALID")

    issues = c.execute("""
        SELECT issue_id, instrument_id
        FROM market_data_quality_issues
        WHERE batch_id=?
          AND issue_code='INSTRUMENT_NOT_REGISTERED'
          AND resolved_at IS NULL
    """, (BATCH_ID,)).fetchall()

    rejected = {str(r["instrument_id"]).strip() for r in issues
                if r["instrument_id"] is not None}

    raw_map = {}
    for row in raw_rows:
        if isinstance(row, dict):
            iid = code(row)
            if iid:
                raw_map.setdefault(iid, row)

    if len(rejected) != 270:
        raise RuntimeError(
            f"UNEXPECTED_REJECTION_COUNT: {len(rejected)}; expected 270"
        )

    missing_raw = rejected - set(raw_map)
    if missing_raw:
        raise RuntimeError(f"RAW_RECORDS_MISSING: {len(missing_raw)}")

    existing_ids = {
        str(r[0]) for r in c.execute(
            "SELECT instrument_id FROM instruments"
        )
    }
    already_registered = rejected & existing_ids
    if already_registered:
        raise RuntimeError(
            f"IDENTITY_COLLISION: {len(already_registered)}"
        )

    targets = []
    for iid in sorted(rejected):
        row = raw_map[iid]
        sym = symbol(row)
        if not sym:
            raise RuntimeError(f"SYMBOL_MISSING_FOR_ID: {iid}")
        targets.append((iid, sym, row))

    record_ids = {
        str(r[0]) for r in c.execute("""
            SELECT instrument_id FROM market_data_records
            WHERE batch_id=?
        """, (BATCH_ID,))
    }
    unexpected_existing = rejected & record_ids
    if unexpected_existing:
        raise RuntimeError(
            f"RECORDS_ALREADY_EXIST_FOR_REJECTED_IDS: {len(unexpected_existing)}"
        )

    print("PACKAGE: DB-04E")
    print("MODE:", "APPLY" if apply else "DRY_RUN")
    print("REJECTED_IDS_VALIDATED:", len(targets))
    print("RAW_ROWS_MATCHED:", len(targets))
    print("NEW_INSTRUMENTS:", len(targets))
    print("NEW_MARKET_RECORDS:", len(targets))
    print("DATE_INFERENCE: false")
    print("TIMEZONE_INFERENCE: false")
    print("SCHEMA_CHANGES: false")

    if not apply:
        print("STATUS: READY_FOR_APPLY")
        print("DATABASE_CHANGED: false")
        c.close()
        return

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    backup = BACKUP_DIR / f"pre_db04e_{stamp}.sqlite3"

    dst = sqlite3.connect(str(backup))
    c.backup(dst)
    dst.close()
    backup_hash = digest(backup)

    inserted_instruments = 0
    inserted_records = 0
    resolved_issues = 0
    received = now()

    try:
        c.execute("BEGIN IMMEDIATE")

        for iid, sym, row in targets:
            values = {
                "instrument_id": iid,
                "symbol": sym,
                "name": pick(row, (
                    "lVal30", "name", "instrumentName"
                ), ""),
                "isin": pick(row, ("cIsin", "isin")),
                "market": pick(row, ("market", "marketCode")),
                "instrument_type": None,
                "status": "unknown",
                "active": None,
                "source_id": SOURCE_ID,
                "source_updated_at": None,
                "fetched_at": received,
                "raw_json": js(row)
            }
            data = {k: v for k, v in values.items() if k in ic}
            names = list(data)
            sql = (
                f'INSERT INTO instruments ({",".join(chr(34)+x+chr(34) for x in names)}) '
                f'VALUES ({",".join("?" for _ in names)})'
            )
            c.execute(sql, [data[k] for k in names])
            inserted_instruments += 1

            content = js({
                "source": SOURCE_ID,
                "dataset": DATASET,
                "record": row
            })
            record_values = {
                "instrument_id": iid,
                "symbol": sym,
                "dataset_type": DATASET,
                "observation_time": None,
                "received_at": received,
                "source_id": SOURCE_ID,
                "source_record_id": iid,
                "raw_json": js(row),
                "normalized_json": "{}",
                "content_hash": sha(content),
                "quality_status": "incomplete",
                "adjustment_status": None,
                "unit_metadata_json": "{}",
                "batch_id": BATCH_ID
            }
            data = {
                k: v for k, v in record_values.items() if k in mc
            }
            names = list(data)
            sql = (
                f'INSERT INTO market_data_records ({",".join(chr(34)+x+chr(34) for x in names)}) '
                f'VALUES ({",".join("?" for _ in names)})'
            )
            c.execute(sql, [data[k] for k in names])
            record_id = c.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]
            inserted_records += 1

            if {"record_id", "issue_code", "severity",
                "details_json", "detected_at"}.issubset(qc):
                qvalues = {
                    "record_id": record_id,
                    "batch_id": BATCH_ID,
                    "instrument_id": iid,
                    "issue_code": "SOURCE_DATE_UNAVAILABLE",
                    "severity": "warning",
                    "field_name": "observation_time",
                    "details_json": js({
                        "reason": "Source payload does not provide a verified date.",
                        "source_time_not_promoted_to_timestamp": True
                    }),
                    "detected_at": received,
                    "resolved_at": None
                }
                qdata = {k: v for k, v in qvalues.items() if k in qc}
                qnames = list(qdata)
                c.execute(
                    f'INSERT INTO market_data_quality_issues '
                    f'({",".join(chr(34)+x+chr(34) for x in qnames)}) '
                    f'VALUES ({",".join("?" for _ in qnames)})',
                    [qdata[k] for k in qnames]
                )

        c.execute("""
            UPDATE market_data_quality_issues
            SET resolved_at=?
            WHERE batch_id=?
              AND issue_code='INSTRUMENT_NOT_REGISTERED'
              AND resolved_at IS NULL
        """, (received, BATCH_ID))
        resolved_issues = c.execute(
            "SELECT changes()"
        ).fetchone()[0]

        remaining = c.execute("""
            SELECT COUNT(*) FROM market_data_quality_issues
            WHERE batch_id=?
              AND issue_code='INSTRUMENT_NOT_REGISTERED'
              AND resolved_at IS NULL
        """, (BATCH_ID,)).fetchone()[0]

        total_records = c.execute("""
            SELECT COUNT(*) FROM market_data_records WHERE batch_id=?
        """, (BATCH_ID,)).fetchone()[0]

        if (inserted_instruments != 270 or inserted_records != 270
                or resolved_issues != 270 or remaining != 0
                or total_records != int(batch["record_count"])):
            raise RuntimeError("TRANSACTION_ACCEPTANCE_CHECK_FAILED")

        c.execute("""
            UPDATE market_data_batches
            SET inserted_count=?, rejected_count=0, status='completed',
                completed_at=?
            WHERE batch_id=?
        """, (total_records, received, BATCH_ID))

        integrity = c.execute("PRAGMA integrity_check").fetchone()[0]
        fk = c.execute("PRAGMA foreign_key_check").fetchall()
        if integrity != "ok" or fk:
            raise RuntimeError("DATABASE_INTEGRITY_CHECK_FAILED")

        c.commit()

    except Exception:
        c.rollback()
        c.close()
        raise

    after_hash = digest(DB)
    report = {
        "package": "DB-04E",
        "status": "PASS",
        "mode": "apply",
        "batch_id": BATCH_ID,
        "registered_instruments": inserted_instruments,
        "inserted_market_records": inserted_records,
        "resolved_rejection_issues": resolved_issues,
        "remaining_rejections": 0,
        "batch_status": "completed",
        "records_in_batch": total_records,
        "normalization_status": "incomplete_raw_preserved",
        "observation_time_inferred": False,
        "timezone_inferred": False,
        "schema_changes": False,
        "backup_path": str(backup),
        "backup_sha256": backup_hash,
        "database_sha256_after": after_hash,
        "integrity_check": integrity,
        "foreign_key_violations": len(fk)
    }

    report_path = REPORT_DIR / f"DB04E_APPLY_{stamp}.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    c.close()

    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("REPORT:", report_path)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    main(args.apply)
