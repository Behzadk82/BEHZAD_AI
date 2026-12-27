from datetime import datetime
import math

def validate_market_history(rows):
 if not isinstance(rows,list) or len(rows)<2: raise ValueError('at least two sourced observations required')
 prev=None; issues=[]
 for i,row in enumerate(rows):
  if not isinstance(row,dict): issues.append(f'{i}:INVALID_ROW'); continue
  for k in ('timestamp','close','source_id','adjustment_policy'):
   if row.get(k) in (None,''): issues.append(f'{i}:MISSING_{k.upper()}')
  if row.get('source_id') in (None,''): continue
  try: t=datetime.fromisoformat(str(row['timestamp']).replace('Z','+00:00'))
  except Exception: issues.append(f'{i}:INVALID_TIMESTAMP'); continue
  if prev is not None and t<=prev: issues.append(f'{i}:NON_MONOTONIC_TIMESTAMP')
  prev=t
  try: p=float(row['close'])
  except Exception: issues.append(f'{i}:INVALID_CLOSE'); continue
  if not math.isfinite(p) or p<=0: issues.append(f'{i}:INVALID_CLOSE')
 if issues: raise ValueError(';'.join(issues))
 policies={x['adjustment_policy'] for x in rows}
 if len(policies)!=1: raise ValueError('mixed adjustment policies')
 sources={x['source_id'] for x in rows}
 return {'valid':True,'observations':len(rows),'source_ids':sorted(sources),'adjustment_policy':next(iter(policies))}

def validate_signal_timing(signal_time, execution_time):
 s=datetime.fromisoformat(str(signal_time).replace('Z','+00:00')); e=datetime.fromisoformat(str(execution_time).replace('Z','+00:00'))
 if e<=s: raise ValueError('execution must occur after signal; look-ahead risk')
 return True

def perturbation_scenarios(prices,signals,engine,fee_bps,slippage_bps):
 scenarios=[]
 for fee_mult,slip_mult in ((1,1),(1.5,1.5),(2,2)):
  scenarios.append({'fee_multiplier':fee_mult,'slippage_multiplier':slip_mult,'result':engine(prices,signals,fee_bps*fee_mult,slippage_bps*slip_mult)})
 return scenarios


def validate_historical_universe(snapshot):
 """Require point-in-time universe evidence to control survivorship bias."""
 if not isinstance(snapshot,list) or not snapshot: raise ValueError('historical universe snapshot required')
 for row in snapshot:
  if not isinstance(row,dict) or not all(row.get(k) for k in ('instrument_id','valid_from','source_id')):
   raise ValueError('each universe row needs instrument_id, valid_from and source_id')
 return {'valid':True,'instrument_count':len({x['instrument_id'] for x in snapshot}),'source_count':len({x['source_id'] for x in snapshot})}

def parameter_sensitivity(parameter_sets, evaluator):
 if not parameter_sets: raise ValueError('parameter_sets required')
 results=[]
 for params in parameter_sets:
  if not isinstance(params,dict): raise TypeError('each parameter set must be a dict')
  value=evaluator(params)
  results.append({'parameters':params,'metrics':value})
 return results
