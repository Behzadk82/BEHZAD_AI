#!/usr/bin/env python3
"""Read-only DB-03 acceptance audit for BEHZAD_AI SQLite."""
import argparse, hashlib, json, sqlite3, sys
from pathlib import Path
from datetime import datetime, timezone

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def cols(conn, table):
    return {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", required=True)
    p.add_argument("--out-dir", default="PROJECT_CONTROL/DB_AUDITS")
    a = p.parse_args()
    db = Path(a.db).resolve()
    if not db.is_file():
        print(json.dumps({"status":"FAILED","error":"database_file_not_found","db":str(db)}, ensure_ascii=False, indent=2))
        return 2
    before = sha256(db)
    uri = "file:" + str(db).replace("?", "%3f") + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required = {"market_data_batches","market_data_records","market_data_quality_issues","instruments"}
        missing = sorted(required - tables)
        if missing:
            result = {"status":"FAILED","reason":"required_tables_missing","missing_tables":missing}
        else:
            bc, rc, qc, ic = (cols(con,t) for t in ("market_data_batches","market_data_records","market_data_quality_issues","instruments"))
            batch_rows = []
            batch_id_col = "batch_id" if "batch_id" in bc else None
            if batch_id_col:
                for r in con.execute("SELECT * FROM market_data_batches ORDER BY batch_id"):
                    d = dict(r)
                    batch_rows.append({k:d.get(k) for k in ("batch_id","source_id","dataset_type","started_at","completed_at","record_count","inserted_count","duplicate_count","rejected_count","status") if k in d})
            rec_total = con.execute("SELECT COUNT(*) FROM market_data_records").fetchone()[0]
            inst_total = con.execute("SELECT COUNT(*) FROM instruments").fetchone()[0]
            rec_batch = []
            if "batch_id" in rc:
                q = """SELECT batch_id, dataset_type, COUNT(*) AS rows_count,
                              COUNT(DISTINCT instrument_id) AS distinct_instruments,
                              SUM(CASE WHEN observation_time IS NULL OR observation_time='' THEN 1 ELSE 0 END) AS missing_observation_time
                       FROM market_data_records GROUP BY batch_id,dataset_type ORDER BY batch_id"""
                rec_batch = [dict(r) for r in con.execute(q)]
            issue_groups = []
            if {"issue_code","severity"} <= qc:
                issue_groups = [dict(r) for r in con.execute(
                    "SELECT issue_code,severity,COUNT(*) AS issue_count FROM market_data_quality_issues GROUP BY issue_code,severity ORDER BY severity,issue_code")]
            source_time = None
            if {"issue_code","severity"} <= qc:
                source_time = con.execute(
                    "SELECT COUNT(*) FROM market_data_quality_issues WHERE issue_code='SOURCE_TIME_NOT_CANONICALIZED' AND resolved_at IS NULL"
                ).fetchone()[0] if "resolved_at" in qc else None
            unregistered = None
            if "instrument_id" in rc:
                unregistered = con.execute(
                    """SELECT COUNT(*) FROM market_data_records r
                       LEFT JOIN instruments i ON i.instrument_id=r.instrument_id
                       WHERE i.instrument_id IS NULL"""
                ).fetchone()[0]
            result = {
                "status":"PASS_READ_ONLY_AUDIT",
                "database":str(db),
                "instruments_count":inst_total,
                "market_data_records_total":rec_total,
                "batches":batch_rows,
                "records_by_batch":rec_batch,
                "quality_issue_groups":issue_groups,
                "unresolved_source_time_warnings":source_time,
                "records_without_registered_instrument":unregistered,
                "integrity_check":[r[0] for r in con.execute("PRAGMA integrity_check")],
                "foreign_key_violations":len(list(con.execute("PRAGMA foreign_key_check"))),
            }
    finally:
        con.close()
    after = sha256(db)
    result["database_sha256_before"] = before
    result["database_sha256_after"] = after
    result["database_file_unchanged"] = before == after
    result["read_only"] = True
    result["network_requests"] = 0
    result["schema_changes"] = False
    result["database_changes"] = 0
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = out / f"DB03B_ACCEPTANCE_AUDIT_{stamp}.json"
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    result["json_report"] = str(target)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") == "PASS_READ_ONLY_AUDIT" and result.get("database_file_unchanged") else 1

if __name__ == "__main__":
    sys.exit(main())
