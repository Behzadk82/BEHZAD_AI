#!/usr/bin/env python3
"""Read-only diagnostics for rejected DB-03 market-watch rows."""
import argparse, hashlib, json, sqlite3
from datetime import datetime, timezone
from pathlib import Path
TABLES={
'market_data_batches':{'batch_id','source_id','dataset_type','record_count','inserted_count','duplicate_count','rejected_count','status','metadata_json','started_at','completed_at'},
'market_data_quality_issues':{'issue_id','record_id','batch_id','instrument_id','issue_code','severity','field_name','details_json','detected_at','resolved_at'},
'market_data_records':{'record_id','instrument_id','symbol','dataset_type','batch_id','raw_json','normalized_json','quality_status'},
'instruments':{'instrument_id','symbol','name','isin','market','instrument_type','status','active'}}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for c in iter(lambda:f.read(1024*1024),b''): h.update(c)
 return h.hexdigest()
def main():
 p=argparse.ArgumentParser(); p.add_argument('--db',required=True); p.add_argument('--batch-id',type=int); p.add_argument('--sample-limit',type=int,default=30); a=p.parse_args()
 db=Path(a.db).resolve()
 if not db.is_file(): raise SystemExit(json.dumps({'status':'BLOCKED','error':'database_not_found','db':str(db)}))
 before=sha(db); conn=sqlite3.connect(f'file:{db}?mode=ro',uri=True); conn.row_factory=sqlite3.Row
 try:
  conn.execute('PRAGMA query_only=ON'); missing=[]
  for t,cols in TABLES.items():
   if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(t,)).fetchone(): missing.append('missing_table:'+t); continue
   actual={r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')}
   if cols-actual: missing.append(f'missing_columns:{t}:{sorted(cols-actual)}')
  if missing: raise RuntimeError(';'.join(missing))
  if a.batch_id is None: b=conn.execute("SELECT * FROM market_data_batches WHERE source_id='tsetmc_cdn_unofficial' AND dataset_type='market_watch' ORDER BY batch_id DESC LIMIT 1").fetchone()
  else: b=conn.execute('SELECT * FROM market_data_batches WHERE batch_id=?',(a.batch_id,)).fetchone()
  if not b: raise RuntimeError('batch_not_found')
  bid=b['batch_id']
  groups=[dict(r) for r in conn.execute('''SELECT issue_code,severity,field_name,COUNT(*) issue_count,COUNT(DISTINCT instrument_id) distinct_instruments FROM market_data_quality_issues WHERE batch_id=? GROUP BY issue_code,severity,field_name ORDER BY severity,issue_code''',(bid,))]
  samples=[]
  codes=sorted({x['issue_code'] for x in groups if x['severity']=='error'})
  for code in codes:
   for r in conn.execute('''SELECT issue_id,record_id,instrument_id,issue_code,severity,field_name,details_json,detected_at FROM market_data_quality_issues WHERE batch_id=? AND issue_code=? AND severity='error' ORDER BY issue_id LIMIT ?''',(bid,code,a.sample_limit)):
    x=dict(r)
    try: x['details']=json.loads(x.pop('details_json') or '{}')
    except Exception: x['details_parse_error']=x.pop('details_json')
    if x.get('instrument_id'):
     q=conn.execute('SELECT instrument_id,symbol,name,isin,market,instrument_type,status,active FROM instruments WHERE instrument_id=?',(x['instrument_id'],)).fetchone(); x['instrument']=dict(q) if q else None
    samples.append(x)
  warnings=conn.execute("SELECT COUNT(*) FROM market_data_quality_issues WHERE batch_id=? AND severity='warning'",(bid,)).fetchone()[0]
  stored=conn.execute('SELECT COUNT(*) FROM market_data_records WHERE batch_id=?',(bid,)).fetchone()[0]
  result={'status':'DIAGNOSTICS_READY','read_only':True,'batch':dict(b),'stored_records_count':stored,'quality_warning_count':warnings,'quality_issue_groups':groups,'rejected_issue_samples':samples,'interpretation':'Error-severity issue groups are rejection reasons; warning-severity issues are not rejected rows.'}
 finally: conn.close()
 after=sha(db); result.update(database_sha256_before=before,database_sha256_after=after,database_file_unchanged=(before==after))
 stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'); out=db.parent.parent/'PROJECT_CONTROL'/'DB_AUDITS'; out.mkdir(parents=True,exist_ok=True)
 jp=out/f'DB03A_REJECTION_DIAGNOSTICS_{stamp}.json'; mp=out/f'DB03A_REJECTION_DIAGNOSTICS_{stamp}.md'
 jp.write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')
 lines=['# DB-03A — تشخیص رکوردهای ردشده','',f"Batch ID: {bid}",f"Received: {b['record_count']}",f"Inserted: {b['inserted_count']}",f"Duplicates: {b['duplicate_count']}",f"Rejected: {b['rejected_count']}",f'Stored rows: {stored}',f'Warnings: {warnings}',f'Database unchanged: {before==after}','','## Issue groups']
 for x in groups: lines.append(f"- {x['issue_code']} | {x['severity']} | field={x['field_name']} | count={x['issue_count']} | instruments={x['distinct_instruments']}")
 lines+=['','## Error samples']
 for x in samples: lines.append('- '+json.dumps(x,ensure_ascii=False,default=str))
 lines+=['','Read-only report; no records were inserted, updated, or deleted.']; mp.write_text('\n'.join(lines)+'\n',encoding='utf-8')
 result['json_report']=str(jp); result['markdown_report']=str(mp); print(json.dumps(result,ensure_ascii=False,indent=2,default=str))
if __name__=='__main__': main()
