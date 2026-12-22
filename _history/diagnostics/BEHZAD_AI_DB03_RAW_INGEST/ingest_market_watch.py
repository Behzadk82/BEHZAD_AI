#!/usr/bin/env python3
"""DB-03: persist live TSETMC market-watch into existing central tables."""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, sys, uuid
from datetime import datetime, timezone
from pathlib import Path

SOURCE_ID = "tsetmc_cdn_unofficial"
SOURCE_NAME = "TSETMC CDN (undocumented)"
DATASET = "market_watch"

def now(): return datetime.now(timezone.utc).isoformat()
def dump(value): return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False)
def sha(value): return hashlib.sha256(value.encode("utf-8")).hexdigest()
def pick(row, *keys):
    for key in keys:
        if row.get(key) not in (None, ""): return row[key]
    return None

REQUIRED = {
 "market_data_records": {"record_id","instrument_id","symbol","dataset_type","observation_time","received_at","source_id","source_record_id","raw_json","normalized_json","content_hash","quality_status","adjustment_status","unit_metadata_json","batch_id"},
 "market_data_batches": {"batch_id","source_id","dataset_type","started_at","completed_at","record_count","inserted_count","duplicate_count","rejected_count","status","metadata_json"},
 "market_data_source_status": {"source_id","source_name","source_type","enabled","last_attempt_at","last_success_at","last_status","last_error","metadata_json"},
 "market_data_quality_issues": {"issue_id","record_id","batch_id","instrument_id","issue_code","severity","field_name","details_json","detected_at","resolved_at"},
 "instruments": {"instrument_id","symbol","name","isin","market","instrument_type","status","active","source_id","source_updated_at","fetched_at","raw_json"},
}

def inspect_schema(conn):
    problems=[]
    for table, expected in REQUIRED.items():
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
            problems.append(f"missing_table:{table}"); continue
        actual={r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}
        missing=expected-actual
        if missing: problems.append(f"missing_columns:{table}:{','.join(sorted(missing))}")
    return problems

def normalized_market_watch(row):
    return {
      "instrument_id":str(pick(row,"insCode","inscode","instrumentId","instrumentID","instrument_id","insID","insId","id") or "").strip(),
      "symbol":str(pick(row,"lva","lVa","LVA","lVal18AFC","symbol","ticker","Symbol","shortName","shortname","instrumentName") or "").strip(),
      "last_price":pick(row,"pDrCotVal","last","lastPrice"),
      "closing_price":pick(row,"pClosing","closingPrice"),
      "previous_close":pick(row,"priceYesterday","yClose","pYesterday"),
      "open_price":pick(row,"priceFirst","pFirst","open"),
      "high_price":pick(row,"priceMax","pMax","high"),
      "low_price":pick(row,"priceMin","pMin","low"),
      "volume":pick(row,"qTotTran5J","volume"),
      "value":pick(row,"qTotCap","value"),
      "trade_count":pick(row,"zTotTran","tradeCount"),
      "source_date":pick(row,"dEven","date","lastDate"),
      "source_time":pick(row,"hEven","time"),
      "price_unit":None,"volume_unit":None,"adjustment_status":"unknown",
      "normalization_version":"db03_tsetmc_market_watch_v1"
    }

def make_backup(db_path, backup_dir):
    backup_dir.mkdir(parents=True,exist_ok=True)
    dest=backup_dir/f"pre_db03_market_watch_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.sqlite3"
    src=sqlite3.connect(str(db_path)); out=sqlite3.connect(str(dest))
    try: src.backup(out)
    finally: out.close(); src.close()
    return dest,hashlib.sha256(dest.read_bytes()).hexdigest()

def dry_run(db_path):
    conn=sqlite3.connect(f"file:{db_path}?mode=ro",uri=True)
    try:
      conn.execute("PRAGMA query_only=ON")
      problems=inspect_schema(conn)
      if problems: return {"status":"BLOCKED_SCHEMA","schema_issues":problems}
      n=conn.execute("SELECT COUNT(*) FROM instruments").fetchone()[0]
      return {"status":"READY_FOR_LIVE_INGEST","mode":"dry_run","schema":"compatible","instruments_available":n,"target_dataset":DATASET,"target_tables":["market_data_batches","market_data_records","market_data_quality_issues","market_data_source_status"],"schema_changes":False,"network_requests":0,"database_changes":0,"notice":"Dry-run validates local schema only; live source count is known only after --apply."}
    finally: conn.close()

def run_live(db_path, project_root):
    sys.path.insert(0,str(project_root))
    from src.data.providers import TsetmcProvider
    provider=TsetmcProvider(); rows=provider.market_watch(); raw_response=getattr(provider,"last_market_watch_raw",None)
    if not isinstance(rows,list): raise TypeError("TSETMC market-watch response is not a list")
    fetched=now(); run_id=str(uuid.uuid4()); inserted=duplicates=rejected=0; issues=[]
    conn=sqlite3.connect(str(db_path),timeout=30); conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON"); conn.execute("PRAGMA busy_timeout=30000")
    try:
      problems=inspect_schema(conn)
      if problems: raise RuntimeError("Schema mismatch: "+"; ".join(problems))
      conn.execute("""INSERT INTO market_data_source_status(source_id,source_name,source_type,enabled,metadata_json) VALUES(?,?,?,1,?) ON CONFLICT(source_id) DO UPDATE SET source_name=excluded.source_name,source_type=excluded.source_type,enabled=1,metadata_json=excluded.metadata_json""",(SOURCE_ID,SOURCE_NAME,"market_data",dump({"base_url":"https://cdn.tsetmc.com/api","trust_level":"unofficial","adapter":"TsetmcProvider"})))
      cur=conn.execute("""INSERT INTO market_data_batches(source_id,dataset_type,started_at,status,metadata_json) VALUES(?,?,?,'running',?)""",(SOURCE_ID,DATASET,fetched,dump({"run_id":run_id,"provider":"TSETMC","response_type":type(raw_response).__name__,"response_keys":sorted(raw_response.keys()) if isinstance(raw_response,dict) else [],"raw_response_json":raw_response,"raw_response_sha256":sha(dump(raw_response))})))
      batch_id=cur.lastrowid
      for row in rows:
        if not isinstance(row,dict):
          rejected+=1; issues.append((None,None,"INVALID_RECORD","error",None,{"reason":"non_object_row"})); continue
        norm=normalized_market_watch(row); iid=norm["instrument_id"]; symbol=norm["symbol"]
        if not iid or not symbol:
          rejected+=1; issues.append((None,iid or None,"MISSING_STABLE_IDENTITY","error",None,{})); continue
        if not conn.execute("SELECT 1 FROM instruments WHERE instrument_id=?",(iid,)).fetchone():
          rejected+=1; issues.append((None,iid,"INSTRUMENT_NOT_REGISTERED","error","instrument_id",{"symbol":symbol})); continue
        raw_json=dump(row); normalized_json=dump(norm)
        content_hash=sha(dump({"source_id":SOURCE_ID,"dataset_type":DATASET,"instrument_id":iid,"raw":row}))
        quality="valid"
        quality="incomplete"
        issues.append((None,iid,"SOURCE_TIME_NOT_CANONICALIZED","warning","observation_time",{"source_date":norm["source_date"],"source_time":norm["source_time"],"reason":"Source timezone/format has not been verified; observation_time is intentionally NULL."}))
        try:
          cur=conn.execute("""INSERT INTO market_data_records(instrument_id,symbol,dataset_type,observation_time,received_at,source_id,source_record_id,raw_json,normalized_json,content_hash,quality_status,adjustment_status,unit_metadata_json,batch_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(iid,symbol,DATASET,None,fetched,SOURCE_ID,iid,raw_json,normalized_json,content_hash,quality,"unknown",dump({"price_unit":None,"volume_unit":None,"currency":None}),batch_id))
          inserted+=1; record_id=cur.lastrowid
          issues=[(record_id if x[0] is None and x[2]=="SOURCE_TIME_NOT_CANONICALIZED" and x[1]==iid else x[0],*x[1:]) for x in issues]
        except sqlite3.IntegrityError: duplicates+=1
      for rec_id,iid,code,severity,field,details in issues:
        conn.execute("""INSERT INTO market_data_quality_issues(record_id,batch_id,instrument_id,issue_code,severity,field_name,details_json,detected_at) VALUES(?,?,?,?,?,?,?,?)""",(rec_id,batch_id,iid,code,severity,field,dump(details),now()))
      status="completed" if rejected==0 else ("partial" if inserted or duplicates else "failed")
      conn.execute("UPDATE market_data_batches SET completed_at=?,record_count=?,inserted_count=?,duplicate_count=?,rejected_count=?,status=? WHERE batch_id=?",(now(),len(rows),inserted,duplicates,rejected,status,batch_id))
      conn.execute("UPDATE market_data_source_status SET last_attempt_at=?,last_success_at=CASE WHEN ?='completed' THEN ? ELSE last_success_at END,last_status=?,last_error=? WHERE source_id=?",(fetched,status,now(),"success" if status=="completed" else status,None if status=="completed" else f"rejected={rejected}",SOURCE_ID))
      conn.commit(); integrity=conn.execute("PRAGMA integrity_check").fetchone()[0]; fk=conn.execute("PRAGMA foreign_key_check").fetchall()
      return {"status":"PASS" if integrity=="ok" and not fk and status=="completed" else ("PARTIAL" if integrity=="ok" and not fk and status=="partial" else "FAIL"),"mode":"apply","run_id":run_id,"source_id":SOURCE_ID,"dataset_type":DATASET,"records_seen":len(rows),"inserted":inserted,"duplicates":duplicates,"rejected":rejected,"batch_id":batch_id,"batch_status":status,"raw_response_preserved_per_record":True,"normalization_version":"db03_tsetmc_market_watch_v1","integrity_check":integrity,"foreign_key_violations":len(fk),"schema_changes":False,"raw_envelope_preserved":"Parsed provider response envelope is stored in batch metadata_json; each instrument row is also preserved in raw_json. HTTP response bytes/headers are not captured by the current provider adapter."}
    except Exception: conn.rollback(); raise
    finally: conn.close()

def main(argv=None):
    p=argparse.ArgumentParser(description="BEHZAD_AI DB-03 live TSETMC market-watch persistence")
    p.add_argument("--db",required=True); p.add_argument("--project-root",default="."); p.add_argument("--apply",action="store_true")
    a=p.parse_args(argv); db=Path(a.db).resolve(); root=Path(a.project_root).resolve()
    if not db.is_file(): print(json.dumps({"status":"BLOCKED","error":f"database_not_found:{db}"},ensure_ascii=False)); return 2
    if not a.apply: result=dry_run(db)
    else:
      pre=dry_run(db)
      if pre["status"]!="READY_FOR_LIVE_INGEST": result=pre
      else:
        backup,backup_hash=make_backup(db,root/"PROJECT_CONTROL"/"backups")
        result=run_live(db,root); result["backup_path"]=str(backup); result["backup_sha256"]=backup_hash
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result.get("status") in ("READY_FOR_LIVE_INGEST","PASS") else 1

if __name__=="__main__": raise SystemExit(main())
