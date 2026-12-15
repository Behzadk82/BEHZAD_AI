"""Master-reference-safe behavioral finance catalog."""
from datetime import datetime
BIAS_ITEMS={
 '16.1':'Loss Aversion','16.2':'Confirmation Bias','16.3':'Anchoring Bias','16.4':'Overconfidence Bias',
 '16.5':'Herd Behavior','16.6':'Recency Bias','16.7':'Availability Bias','16.8':'Disposition Effect','16.9':'Mental Accounting'
}
UNRESOLVED={'16.10':{'label':'متن مرجع مادر ناقص است (Prospect خ)','status':'AWAITING_MASTER_REFERENCE','confirmed_name':None}}
def validate_evidence(item):
 if not isinstance(item,dict): raise TypeError('evidence item must be an object')
 required=('evidence','source','observed_at')
 missing=[k for k in required if item.get(k) in (None,'')]
 if missing: raise ValueError('missing evidence fields: '+','.join(missing))
 try: datetime.fromisoformat(str(item['observed_at']).replace('Z','+00:00'))
 except Exception as e: raise ValueError('observed_at must be ISO-8601') from e
 score=item.get('score'); conf=item.get('confidence')
 for name,v in [('score',score),('confidence',conf)]:
  if v is not None and (isinstance(v,bool) or not isinstance(v,(int,float)) or not 0<=v<=1): raise ValueError(name+' must be in [0,1]')
 return True
def assess(evidence):
 out={}
 for ref,name in BIAS_ITEMS.items():
  raw=evidence.get(ref)
  if raw is None: out[ref]={'name':name,'status':'AWAITING_EVIDENCE','score':None}; continue
  validate_evidence(raw); out[ref]={'name':name,'status':'EVIDENCE_RECORDED_NOT_DIAGNOSIS','score':raw.get('score'),'source':raw['source'],'observed_at':raw['observed_at'],'confidence':raw.get('confidence')}
 out.update(UNRESOLVED)
 return {'items':out,'confirmed_bias_count':len(BIAS_ITEMS),'unresolved_master_items':list(UNRESOLVED),'interpretation':'Descriptive research only; not a psychological diagnosis.'}
