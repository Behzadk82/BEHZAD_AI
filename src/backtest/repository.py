import json, uuid
from math import isfinite
from datetime import datetime, timezone
from contextlib import closing


def _number(value):
    if isinstance(value,bool):
        return None
    try:
        number=float(value)
    except (TypeError,ValueError,OverflowError):
        return None
    return number if isfinite(number) else None


class BacktestRepository:
 def __init__(self,db): self.db=db
 def save_run(self,strategy_id,source_id,start,end,frequency,adjustment_policy,fee_bps,slippage_bps,metrics,validation):
  if not all([strategy_id,source_id,start,end,frequency,adjustment_policy]): raise ValueError('strategy, source, date range, frequency and adjustment policy required')
  if end<=start: raise ValueError('invalid data range')
  fee=_number(fee_bps); slippage=_number(slippage_bps)
  if fee is None or slippage is None or fee<0 or slippage<0: raise ValueError('fee_bps and slippage_bps must be finite non-negative costs')
  with closing(self.db.connect()) as c:
   c.execute('INSERT INTO backtest_runs VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),strategy_id,source_id,start,end,frequency,adjustment_policy,fee,slippage,json.dumps(metrics,allow_nan=False),json.dumps(validation,allow_nan=False),datetime.now(timezone.utc).isoformat())); c.commit()

 def record_fill(self,instrument_id,side,quantity,price,fee,source_id,executed_at,strategy_id):
  quantity=_number(quantity); price=_number(price); fee=_number(fee)
  if side not in ('BUY','SELL') or quantity is None or quantity<=0 or price is None or price<=0 or fee is None or fee<0 or not source_id or not executed_at or not strategy_id:
   raise ValueError('invalid paper-trading fill; side, positive quantity/price, fee and provenance required')
  with closing(self.db.connect()) as c:
   c.execute('INSERT INTO paper_trading_fills VALUES(?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),str(strategy_id),instrument_id,side,quantity,price,fee,source_id,executed_at)); c.commit()
  return {'recorded':True,'paper_only':True}
