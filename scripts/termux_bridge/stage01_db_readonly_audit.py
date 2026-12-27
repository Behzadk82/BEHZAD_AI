#!/usr/bin/env python3
"""Strict read-only audit of the single operational SQLite file."""
from __future__ import annotations
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

EXPECTED_PROJECT=Path("/storage/emulated/0/Download/BEHZAD_AI")
DB_PATH=EXPECTED_PROJECT/"database"/"behzad_ai.sqlite3"
TABLE_ALLOWLIST={
    "data_sources","instruments","instrument_identity_registry","instrument_aliases",
    "market_data_records","market_observations","market_history_records",
    "company_documents","market_data_batches","market_data_quality_issues",
    "data_quality_issues","company_identity_registry","company_instrument_links",
    "schema_migrations","migration_history","db_migrations","migrations"
}

def _signature(path):
    path=Path(path)
    try:
        st=path.stat()
        return {"exists":True,"size":st.st_size,"mtime_ns":st.st_mtime_ns,"inode":st.st_ino}
    except FileNotFoundError:
        return {"exists":False}

def _quote_identifier(value):
    return '"' + str(value).replace('"','""') + '"'

def audit_database(db_path, report_dir):
    path=Path(db_path)
    report_dir=Path(report_dir)
    if path.is_symlink():
        result={"status":"BLOCKED_SYMLINK","database_access":"NOT_OPENED"}
    elif not path.is_file():
        result={"status":"DATABASE_NOT_FOUND","database_access":"NOT_OPENED",
                "database_path":str(path)}
    else:
        wal=Path(str(path)+"-wal")
        shm=Path(str(path)+"-shm")
        journal=Path(str(path)+"-journal")
        sidecars=(wal,shm,journal)
        before={str(item):_signature(item) for item in (path,*sidecars)}
        if any(before[str(item)]["exists"] for item in sidecars):
            result={"status":"BLOCKED_SQLITE_SIDECAR_PRESENT",
                    "database_access":"NOT_OPENED","database_path":str(path),
                    "sidecars":{item.name:before[str(item)] for item in sidecars}}
        else:
            connection=None
            try:
                uri=path.resolve(strict=True).as_uri()+"?mode=ro"
                connection=sqlite3.connect(uri,uri=True,timeout=8,isolation_level=None)
                connection.execute("PRAGMA query_only=ON")
                connection.execute("PRAGMA trusted_schema=OFF")
                quick=connection.execute("PRAGMA quick_check").fetchall()
                fk=connection.execute("PRAGMA foreign_key_check").fetchall()
                tables={row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
                counts={}
                for name in sorted(TABLE_ALLOWLIST & tables):
                    counts[name]=connection.execute(
                        "SELECT COUNT(*) FROM "+_quote_identifier(name)).fetchone()[0]
                migration_tables=sorted(name for name in tables if "migration" in name.lower())
                result={
                    "status":"PASS" if quick==[("ok",)] and not fk else "CHECK_FAILED",
                    "database_access":"READ_ONLY",
                    "database_path":str(path.resolve()),
                    "database_size_bytes":before[str(path)]["size"],
                    "sqlite_quick_check":[row[0] for row in quick],
                    "foreign_key_violation_count":len(fk),
                    "table_count":len(tables),
                    "allowlisted_table_counts":counts,
                    "migration_tables":migration_tables,
                    "migration_table_counts":{
                        name:connection.execute("SELECT COUNT(*) FROM "+_quote_identifier(name)).fetchone()[0]
                        for name in migration_tables
                    },
                    "raw_payloads_read":"NO",
                    "database_write_statements":"NONE"
                }
            except Exception as exc:
                result={"status":"READ_ONLY_AUDIT_FAILED","database_access":"READ_ONLY_ATTEMPTED",
                        "database_path":str(path),"error":type(exc).__name__+": "+str(exc)[:500]}
            finally:
                if connection is not None:
                    connection.close()
            after={str(item):_signature(item) for item in (path,*sidecars)}
            result["file_signatures_before"]=before
            result["file_signatures_after"]=after
            result["database_modified"]="NO" if before==after else "YES_OR_EXTERNAL_CHANGE"
            if before!=after and result.get("status")=="PASS":
                result["status"]="FILE_STATE_CHANGED_DURING_AUDIT"
    result.setdefault("database_modified","NO")
    result["diagnostic"]="BEHZAD_AI_STAGE01_SQLITE_READ_ONLY_AUDIT"
    result["generated_at"]=datetime.now(timezone.utc).isoformat()
    result["project_files_modified"]="NO"
    report_dir.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output=report_dir/f"stage01_db_readonly_{stamp}.json"
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    result["report_path"]=str(output)
    return result

def main():
    report=audit_database(DB_PATH,Path.home()/"behzad_bridge"/"reports")
    print(json.dumps(report,ensure_ascii=False))
    return 0 if report.get("status")=="PASS" and report.get("database_modified")=="NO" else 2

if __name__=="__main__":
    raise SystemExit(main())
