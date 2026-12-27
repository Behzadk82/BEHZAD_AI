import json, uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from contextlib import closing
from .provenance import validate_provenance, canonical_hash
from .engine import REPORT_TYPES
class ReportingRepository:
 def __init__(self,db): self.db=db
 def save_version(self,reference_id,title,report,provenance):
  if reference_id not in REPORT_TYPES: raise ValueError('unknown report reference')
  if not isinstance(title, str) or not title.strip(): raise ValueError('report title is required')
  if not isinstance(report, dict): raise TypeError('report must be an object')
  check=validate_provenance(provenance)
  if not check['valid']: raise ValueError('invalid report provenance: '+','.join(check['issues']))
  payload=json.dumps(report,ensure_ascii=False,sort_keys=True,allow_nan=False)
  prov=json.dumps(provenance,ensure_ascii=False,sort_keys=True,allow_nan=False)
  rows=self.db.execute_readonly('SELECT COALESCE(MAX(report_version),0) AS v FROM analytical_reports WHERE reference_id=? AND title=?',(reference_id,title))
  version=int(rows[0]['v'])+1
  with closing(self.db.connect()) as c:
   c.execute('INSERT INTO analytical_reports VALUES(?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),reference_id,title,version,payload,prov,'PROVENANCE_VALIDATED',datetime.now(timezone.utc).isoformat())); c.commit()
  return {'version':version,'content_hash':canonical_hash(report),'status':'PROVENANCE_VALIDATED'}
 def due_schedules(self, now_iso):
  return due_schedules(self, now_iso)
 def mark_schedule_run(self, schedule_id, run_at, next_run_at):
  return mark_schedule_run(self, schedule_id, run_at, next_run_at)
 def add_schedule(self,reference_id,cadence,timezone_name='Asia/Tehran',next_run_at=None):
  if reference_id not in REPORT_TYPES: raise ValueError('unknown report reference')
  if cadence not in ('DAILY','WEEKLY','MONTHLY','QUARTERLY','YEARLY'): raise ValueError('invalid cadence')
  if not isinstance(timezone_name, str) or not timezone_name.strip(): raise ValueError('timezone_name is required')
  try: ZoneInfo(timezone_name)
  except ZoneInfoNotFoundError as exc: raise ValueError('unknown timezone_name') from exc
  if next_run_at is not None: next_run_at = _require_aware_timestamp(next_run_at, 'next_run_at')
  with closing(self.db.connect()) as c:
   c.execute('INSERT INTO report_schedules VALUES(?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),reference_id,cadence,1,timezone_name,next_run_at,None,datetime.now(timezone.utc).isoformat())); c.commit()
  return {'scheduled':True,'cadence':cadence,'note':'A scheduler/worker must call due schedules; this record alone does not execute reports.'}

def _require_aware_timestamp(value, field):
 try: parsed=datetime.fromisoformat(str(value).replace('Z','+00:00'))
 except (TypeError,ValueError) as exc: raise ValueError(f'{field} must be an ISO timestamp') from exc
 if parsed.tzinfo is None or parsed.utcoffset() is None: raise ValueError(f'{field} must include a timezone')
 return parsed.astimezone(timezone.utc).isoformat()

def due_schedules(self,now_iso):
 normalized_now=_require_aware_timestamp(now_iso,'now_iso')
 return self.db.execute_readonly("SELECT * FROM report_schedules WHERE enabled=1 AND next_run_at IS NOT NULL AND next_run_at<=? ORDER BY next_run_at",(normalized_now,))
def mark_schedule_run(self,schedule_id,run_at,next_run_at):
 from contextlib import closing
 normalized_run=_require_aware_timestamp(run_at,'run_at')
 normalized_next=_require_aware_timestamp(next_run_at,'next_run_at')
 with closing(self.db.connect()) as c:
  cur=c.execute('UPDATE report_schedules SET last_run_at=?,next_run_at=? WHERE schedule_id=? AND enabled=1',(normalized_run,normalized_next,schedule_id)); c.commit()
  if cur.rowcount!=1: raise ValueError('enabled schedule not found')
 return {'updated':True,'scheduler_execution_not_implied':True}
