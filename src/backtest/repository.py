import json, uuid
from datetime import datetime, timezone
from contextlib import closing
class BacktestRepository:
 def __init__(self,db): self.db=db
 def save_run(self,strategy_id,source_id,start,end,frequency,adjustment_policy,fee_bps,slippage_bps,metrics,validation):
  if not all([strategy_id,source_id,start,end,frequency,adjustment_policy]): raise ValueError('strategy, source, date range, frequency and adjustment policy required')
  if end<=start: raise ValueError('invalid data range')
  with closing(self.db.connect()) as c:
   c.execute('INSERT INTO backtest_runs VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),strategy_id,source_id,start,end,frequency,adjustment_policy,float(fee_bps),float(slippage_bps),json.dumps(metrics,allow_nan=False),json.dumps(validation,allow_nan=False),datetime.now(timezone.utc).isoformat())); c.commit()

def record_fill(self,instrument_id,side,quantity,price,fee,source_id,executed_at,strategy_id):
 import uuid
 from contextlib import closing
 if side not in ('BUY','SELL') or float(quantity)<=0 or float(price)<=0 or float(fee)<0 or not source_id or not executed_at or not strategy_id:
  raise ValueError('invalid paper-trading fill; side, positive quantity/price, fee and provenance required')
 with closing(self.db.connect()) as c:
  c.execute('INSERT INTO paper_trading_fills VALUES(?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),strategy_id,instrument_id,side,float(quantity),float(price),float(fee),source_id,executed_at)); c.commit()
 return {'recorded':True,'paper_only':True}
