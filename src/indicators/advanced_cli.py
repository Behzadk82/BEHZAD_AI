from __future__ import annotations
import argparse,json
from .advanced_service import AdvancedIndicatorService

def main(argv=None):
 p=argparse.ArgumentParser(prog='behzad-indicators-advanced',description='BEHZAD_AI Phase 02 ZIP 02 indicator extensions')
 sub=p.add_subparsers(dest='cmd',required=True); sub.add_parser('init'); sub.add_parser('catalog')
 a=sub.add_parser('calculate'); a.add_argument('name'); a.add_argument('--input-json',required=True); a.add_argument('--params-json',default='{}'); a.add_argument('--instrument-id'); a.add_argument('--timeframe',default='1d'); a.add_argument('--no-persist',action='store_true')
 x=p.parse_args(argv); svc=AdvancedIndicatorService()
 try:
  if x.cmd=='init': out={'applied_migrations':svc.initialize(),'registered_indicators':svc.register_catalog(),'database':str(svc.db.path)}
  elif x.cmd=='catalog':
   out=svc.db.execute("SELECT indicator_id,name,category,inputs_json,parameters_json,description,version FROM indicator_definitions WHERE indicator_id LIKE 'IND-%' ORDER BY category,name")
  else: out=svc.calculate(x.name,json.loads(x.input_json),json.loads(x.params_json),x.instrument_id,x.timeframe,not x.no_persist)
  print(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)); return 0
 except Exception as e:
  print(json.dumps({'ok':False,'error':str(e)},ensure_ascii=False,indent=2)); return 1
if __name__=='__main__': raise SystemExit(main())
