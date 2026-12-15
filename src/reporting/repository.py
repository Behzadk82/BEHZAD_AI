import json, uuid
from datetime import datetime, timezone
from contextlib import closing
from .provenance import validate_provenance, canonical_hash
from .engine import REPORT_TYPES
class ReportingRepository:
 def __init__(self,db): self.db=db
 def save_version(self,reference_id,title,report,provenance):
  if reference_id not in REPORT_TYPES: raise ValueError('unknown report reference')
  check=validate_provenance(provenance)
  if not check['valid']: raise ValueError('invalid report provenance: '+','.join(check['issues']))
  payload=json.dumps(report,ensure_ascii=False,sort_keys=True,allow_nan=False)
  prov=json.dumps(provenance,ensure_ascii=False,sort_keys=True,allow_nan=False)
  rows=self.db.execute('SELECT COALESCE(MAX(report_version),0) AS v FROM analytical_reports WHERE reference_id=? AND title=?',(reference_id,title))
  version=int(rows[0]['v'])+1
  with closing(self.db.connect()) as c:
   c.execute('INSERT INTO analytical_reports VALUES(?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),reference_id,title,version,payload,prov,'PROVENANCE_VALIDATED',datetime.now(timezone.utc).isoformat())); c.commit()
  return {'version':version,'content_hash':canonical_hash(report),'status':'PROVENANCE_VALIDATED'}
 def add_schedule(self,reference_id,cadence,timezone_name='Asia/Tehran',next_run_at=None):
  if reference_id not in REPORT_TYPES: raise ValueError('unknown report reference')
  if cadence not in ('DAILY','WEEKLY','MONTHLY','QUARTERLY','YEARLY'): raise ValueError('invalid cadence')
  with closing(self.db.connect()) as c:
   c.execute('INSERT INTO report_schedules VALUES(?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),reference_id,cadence,1,timezone_name,next_run_at,None,datetime.now(timezone.utc).isoformat())); c.commit()
  return {'scheduled':True,'cadence':cadence,'note':'A scheduler/worker must call due schedules; this record alone does not execute reports.'}

def due_schedules(self,now_iso):
 return self.db.execute("SELECT * FROM report_schedules WHERE enabled=1 AND next_run_at IS NOT NULL AND next_run_at<=? ORDER BY next_run_at",(now_iso,))
def mark_schedule_run(self,schedule_id,run_at,next_run_at):
 from contextlib import closing
 with closing(self.db.connect()) as c:
  cur=c.execute('UPDATE report_schedules SET last_run_at=?,next_run_at=? WHERE schedule_id=? AND enabled=1',(run_at,next_run_at,schedule_id)); c.commit()
  if cur.rowcount!=1: raise ValueError('enabled schedule not found')
 return {'updated':True,'scheduler_execution_not_implied':True}
