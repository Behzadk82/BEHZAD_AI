import json,math,uuid
from datetime import datetime,timezone
from .engine import risk_report,concentration,stress_test

def credit_risk(exposure,pd,lgd):
 e,p,l=map(float,(exposure,pd,lgd))
 if not all(map(math.isfinite,(e,p,l))) or e<0 or not 0<=p<=1 or not 0<=l<=1: raise ValueError('invalid credit inputs')
 return {'exposure':e,'pd':p,'lgd':l,'expected_loss':e*p*l}
def liquidity_risk(position_value,average_daily_value):
 p,a=float(position_value),float(average_daily_value)
 if not all(map(math.isfinite,(p,a))) or p<0 or a<=0: raise ValueError('invalid liquidity inputs')
 return {'position_value':p,'average_daily_value':a,'liquidation_days_at_full_adv':p/a}
def operational_risk(loss_events):
 x=[float(v) for v in loss_events]
 if any(not math.isfinite(v) or v<0 for v in x): raise ValueError('invalid loss event')
 return {'event_count':len(x),'total_loss':sum(x),'maximum_loss':max(x,default=0)}
def counterparty_exposure(exposures):
 if not isinstance(exposures,dict) or not exposures: raise ValueError('exposures required')
 x={str(k):float(v) for k,v in exposures.items()}
 if any(not math.isfinite(v) or v<0 for v in x.values()): raise ValueError('invalid exposure')
 total=sum(x.values()); return {'gross_exposure':total,'by_counterparty':x,'largest_share':max(x.values())/total if total else 0}
def risk_limits(metrics,limits):
 if not isinstance(metrics,dict) or not isinstance(limits,dict) or not limits: raise ValueError('metrics and limits required')
 out={}
 for k,lim in limits.items():
  if k not in metrics: out[k]={'status':'NOT_EVALUATED'}; continue
  v,l=float(metrics[k]),float(lim)
  if not math.isfinite(v) or not math.isfinite(l) or l<0: raise ValueError('invalid limit')
  out[k]={'value':v,'limit':l,'status':'BREACH' if v>l else 'OK'}
 return out
def risk_monitor(metrics,limits):
 checks=risk_limits(metrics,limits); states=[v['status'] for v in checks.values()]
 return {'status':'BREACH' if 'BREACH' in states else ('AWAITING_DATA' if 'NOT_EVALUATED' in states else 'OK'),'checks':checks,'evaluated_at':datetime.now(timezone.utc).isoformat()}
def integrated_risk_report(returns,equity=None,weights=None,confidence=.95,periods_per_year=252):
 r=risk_report(returns,equity,confidence,periods_per_year)
 if weights is not None:r['concentration']=concentration(weights)
 r['risk_basis']='observed_input_series';return r
class RiskRepository:
 def __init__(self,database):self.db=database
 def save_assessment(self,subject_id,risk_type,as_of,inputs,result,evidence_refs):
  if not subject_id or not risk_type or not isinstance(evidence_refs,list) or not evidence_refs:raise ValueError('subject, type and evidence required')
  rid=str(uuid.uuid4()); now=datetime.now(timezone.utc).isoformat()
  with self.db.connect() as c:c.execute('INSERT INTO risk_assessments VALUES(?,?,?,?,?,?,?,?)',(rid,subject_id,risk_type,as_of,json.dumps(inputs,sort_keys=True),json.dumps(result,sort_keys=True),json.dumps(evidence_refs),now))
  return {'assessment_id':rid,'status':'RECORDED'}
 def history(self,subject_id):return self.db.execute('SELECT * FROM risk_assessments WHERE subject_id=? ORDER BY as_of',(subject_id,))
