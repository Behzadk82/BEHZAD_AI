import math
BIAS_CATALOG={
 '16.1':'Loss Aversion','16.2':'Confirmation Bias','16.3':'Anchoring Bias','16.4':'Overconfidence Bias',
 '16.5':'Herd Behavior','16.6':'Recency Bias','16.7':'Availability Bias','16.8':'Disposition Effect',
 '16.9':'Mental Accounting','16.10':'UNRESOLVED_MASTER_REFERENCE'
}
def assess_biases(evidence):
 if not isinstance(evidence,dict): raise TypeError('evidence must be dict')
 out={}
 for ref,name in BIAS_CATALOG.items():
  if ref=='16.10':
   out[ref]={'name':name,'status':'AWAITING_MASTER_REFERENCE','score':None,'evidence':None}; continue
  raw=evidence.get(ref)
  if raw is None: out[ref]={'name':name,'status':'UNAVAILABLE','score':None,'evidence':None}; continue
  score=raw.get('score') if isinstance(raw,dict) else raw
  detail=raw.get('evidence') if isinstance(raw,dict) else raw
  if score is not None:
   if isinstance(score,bool): raise ValueError(f'Invalid score for {ref}')
   try: score=float(score)
   except (TypeError,ValueError,OverflowError) as exc: raise ValueError(f'Invalid score for {ref}') from exc
   if not math.isfinite(score) or not 0<=score<=1: raise ValueError(f'Invalid score for {ref}')
  out[ref]={'name':name,'status':'ASSESSED' if score is not None else 'INSUFFICIENT_EVIDENCE','score':score,'evidence':detail}
 return out
def behavioral_report(evidence):
 items=assess_biases(evidence); scores=[v['score'] for v in items.values() if v['score'] is not None]
 return {'stage':16,'items':items,'assessed_count':len(scores),'unassessed_count':len(items)-len(scores),'mean_score':sum(scores)/len(scores) if scores else None,'interpretation':'Descriptive only; not a psychological diagnosis.'}
