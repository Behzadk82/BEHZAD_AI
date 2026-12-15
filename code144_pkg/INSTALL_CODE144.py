#!/usr/bin/env python3
from __future__ import annotations
import ast, hashlib, importlib, inspect, json, shutil, sys, traceback
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'src'/'indicators'
TARGETS={'registry':SRC/'registry.py','catalog':SRC/'mother_catalog.py','execution':SRC/'mother_execution.py'}
STAMP=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
BACKUP=ROOT/'database'/'backups'/f'pre_code144_{STAMP}'
REPORT=ROOT/'reports'/f'STAGE02_BATCH10_CODE144_{STAMP}.json'
MARK='BEHZAD_CODE144_STAGE02_ORDERFLOW_ROUTING_V1'
IRAN_KEYS={
'IRAN_RETAIL_INSTITUTIONAL_BUYING_POWER','IRAN_RETAIL_INSTITUTIONAL_SELLING_POWER','IRAN_RETAIL_AVERAGE_BUY_VALUE','IRAN_RETAIL_AVERAGE_SELL_VALUE','IRAN_BUYER_SELLER_COUNT_RATIO','IRAN_RETAIL_BUY_SELL_VOLUME_RATIO','IRAN_RETAIL_MONEY_INFLOW','IRAN_RETAIL_MONEY_OUTFLOW','IRAN_RETAIL_NET_CASH_FLOW','IRAN_SMALL_TRADE_TURNOVER_VALUE','IRAN_TURNOVER_TO_MARKET_CAP_RATIO','IRAN_SUSPICIOUS_VOLUME_FLAG','IRAN_VOLUME_TO_MONTHLY_AVERAGE_RATIO','IRAN_ACTIVE_BUYER_CODE_COUNT','IRAN_ACTIVE_SELLER_CODE_COUNT','IRAN_BUY_SELL_QUEUE_STATE','IRAN_BUY_SELL_ORDER_VOLUME_RATIO','IRAN_RETAIL_INSTITUTIONAL_OWNERSHIP_CHANGE','IRAN_ORDER_POWER_RATIO','IRAN_BLOCK_TRADE_VALUE','IRAN_FREE_FLOAT_CHANGE','IRAN_VOLUME_TO_FREE_FLOAT_RATIO','IRAN_DIVIDEND_ADJUSTED_RETURN','IRAN_EQUAL_WEIGHT_INDEX_RETURN','IRAN_SYMBOL_INDEX_CORRELATION'}

def write_report(r):
 REPORT.parent.mkdir(parents=True,exist_ok=True); REPORT.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
def transform(path,fn):
 s=path.read_text(encoding='utf-8'); n,d=fn(s)
 if n!=s: path.write_text(n,encoding='utf-8')
 return {'changed':n!=s,**d}
def registry_patch(s):
 # Remove stale optional overlay only when its module is absent.
 stale='''# BEHZAD_CODE105_FIX1_STAGE02_IRAN_BATCH5_REGISTRY_V1\nfrom . import stage02_iran_batch5_code105 as _stage02_iran_batch5_code105\nINDICATORS.update(_stage02_iran_batch5_code105.INDICATORS)\nFUNCTIONS.update(_stage02_iran_batch5_code105.FUNCTIONS)\n'''
 overlay_removed=False
 if not (SRC/'stage02_iran_batch5_code105.py').exists() and stale in s:
  s=s.replace(stale,'',1); overlay_removed=True
 marker='# BEHZAD_CODE144_ORDERFLOW_SEPARATE_REGISTRY_V1'
 if marker not in s:
  anchor='validate_registry()'
  if s.count(anchor)!=1: raise RuntimeError('registry final validation anchor missing/ambiguous')
  block='''# BEHZAD_CODE144_ORDERFLOW_SEPARATE_REGISTRY_V1\n# Keep order-flow implementations in a dedicated namespace: their keys\n# intentionally overlap existing indicator names and must not overwrite them.\nfrom . import orderflow as _behzad_orderflow\nORDERFLOW_INDICATORS = dict(_behzad_orderflow.INDICATORS)\nORDERFLOW_FUNCTIONS = dict(_behzad_orderflow.FUNCTIONS)\nif set(ORDERFLOW_INDICATORS) != set(ORDERFLOW_FUNCTIONS):\n    raise RuntimeError('Order-flow indicator/function registry mismatch')\n\n'''
  s=s.replace(anchor,block+anchor,1)
 return s,{'orderflow_separate_registry':True,'orderflow_keys':20,'optional_code105_overlay_removed':overlay_removed,'collision_policy':'separate_namespace_no_overwrite'}
def catalog_patch(s):
 old='"همبستگی_نماد_با_شاخص_کل": "IRAN_SYMBOL_INDEX_ROLLING_CORRELATION"'
 new='"همبستگی_نماد_با_شاخص_کل": "IRAN_SYMBOL_INDEX_CORRELATION"'
 c=s.count(old)
 if c==1: s=s.replace(old,new,1); return s,{'batch5_alias_repaired':True}
 if c==0 and new in s: return s,{'batch5_alias_repaired':False,'already_correct':True}
 raise RuntimeError(f'Batch5 alias expected once, found {c}')
def execution_patch(s):
 if MARK in s: return s,{'orderflow_dispatch_added':False,'iran_dispatch_added':False,'already_patched':True}
 anchor='    name=name.upper().replace(" ","_").replace("-","_")'
 if s.count(anchor)!=1: raise RuntimeError('calculate name-normalization anchor missing/ambiguous')
 block=r'''\n    # BEHZAD_CODE144_STAGE02_ORDERFLOW_ROUTING_V1\n    # Route overlapping order-flow keys to the dedicated, source-backed module.\n    if name in {\n        "ORDER_FLOW", "FOOTPRINT_CHART", "BID_ASK_IMBALANCE", "MARKET_DEPTH",\n        "DOM", "TIME_AND_SALES", "LIQUIDITY_HEATMAP", "OPEN_INTEREST",\n        "LIQUIDATION_DATA", "ABSORPTION", "ICEBERG_DETECTION",\n        "LARGE_TRADE_DETECTION", "VOLUME_CLUSTERS", "VWAP_DEVIATION",\n        "MARKET_PROFILE", "TPO_PROFILE", "POINT_OF_CONTROL",\n        "ORDER_BOOK_IMBALANCE", "CUMULATIVE_DELTA", "ORDER_FLOW_IMBALANCE"\n    }:\n        if not isinstance(data, dict):\n            raise IndicatorInputError(f"{name} requires a mapping of source-backed inputs")\n        try:\n            from . import registry as _registry\n            _fn = _registry.ORDERFLOW_FUNCTIONS.get(name)\n            if not callable(_fn):\n                raise IndicatorInputError(f"Order-flow function is not registered: {name}")\n            _sig = inspect.signature(_fn)\n            _kwargs = {}\n            for _pname, _p in _sig.parameters.items():\n                if _p.kind in (_p.VAR_POSITIONAL, _p.VAR_KEYWORD):\n                    continue\n                if _pname in params:\n                    _kwargs[_pname] = params[_pname]\n                elif _pname in data:\n                    _kwargs[_pname] = data[_pname]\n                elif _p.default is _p.empty:\n                    raise IndicatorInputError(f"{name} requires source input: {_pname}")\n            _result = _fn(**_kwargs)\n            if name == "ORDER_BOOK_IMBALANCE":\n                return {"indicator":_result,"bid_size":_result.get("bid_size"),\n                        "ask_size":_result.get("ask_size"),"imbalance":_result.get("imbalance"),\n                        "source":"real_order_book_snapshot"}\n            return _result\n        except IndicatorInputError:\n            raise\n        except Exception as _exc:\n            raise IndicatorInputError(f"{name} calculation failed: {_exc}") from _exc\n\n    # Iran-market mother indicators: bind only explicit source fields/parameters.\n    if name in {\n        "IRAN_RETAIL_INSTITUTIONAL_BUYING_POWER", "IRAN_RETAIL_INSTITUTIONAL_SELLING_POWER",\n        "IRAN_RETAIL_AVERAGE_BUY_VALUE", "IRAN_RETAIL_AVERAGE_SELL_VALUE",\n        "IRAN_BUYER_SELLER_COUNT_RATIO", "IRAN_RETAIL_BUY_SELL_VOLUME_RATIO",\n        "IRAN_RETAIL_MONEY_INFLOW", "IRAN_RETAIL_MONEY_OUTFLOW", "IRAN_RETAIL_NET_CASH_FLOW",\n        "IRAN_SMALL_TRADE_TURNOVER_VALUE", "IRAN_TURNOVER_TO_MARKET_CAP_RATIO",\n        "IRAN_SUSPICIOUS_VOLUME_FLAG", "IRAN_VOLUME_TO_MONTHLY_AVERAGE_RATIO",\n        "IRAN_ACTIVE_BUYER_CODE_COUNT", "IRAN_ACTIVE_SELLER_CODE_COUNT",\n        "IRAN_BUY_SELL_QUEUE_STATE", "IRAN_BUY_SELL_ORDER_VOLUME_RATIO",\n        "IRAN_RETAIL_INSTITUTIONAL_OWNERSHIP_CHANGE", "IRAN_ORDER_POWER_RATIO",\n        "IRAN_BLOCK_TRADE_VALUE", "IRAN_FREE_FLOAT_CHANGE",\n        "IRAN_VOLUME_TO_FREE_FLOAT_RATIO", "IRAN_DIVIDEND_ADJUSTED_RETURN",\n        "IRAN_EQUAL_WEIGHT_INDEX_RETURN", "IRAN_SYMBOL_INDEX_CORRELATION"\n    }:\n        if not isinstance(data, dict):\n            raise IndicatorInputError(f"{name} requires a mapping of source-backed inputs")\n        try:\n            from . import registry as _registry\n            _fn = _registry.FUNCTIONS.get(name)\n            if not callable(_fn):\n                raise IndicatorInputError(f"Iran indicator is not registered: {name}")\n            _sig = inspect.signature(_fn)\n            _kwargs = {}\n            for _pname, _p in _sig.parameters.items():\n                if _p.kind in (_p.VAR_POSITIONAL, _p.VAR_KEYWORD):\n                    continue\n                if _pname in params: _kwargs[_pname]=params[_pname]\n                elif _pname in data: _kwargs[_pname]=data[_pname]\n                elif _p.default is _p.empty:\n                    raise IndicatorInputError(f"{name} requires source input: {_pname}")\n            return _fn(**_kwargs)\n        except IndicatorInputError:\n            raise\n        except Exception as _exc:\n            raise IndicatorInputError(f"{name} calculation failed: {_exc}") from _exc\n'''
 block=block.replace('\\n','\n')
 s=s.replace(anchor,anchor+block,1)
 # Remove duplicate legacy ORDER_BOOK_IMBALANCE dispatch blocks. New early route owns this key.
 start=s.find('    # CODE 70: ORDER BOOK SERIES ADAPTER')
 if start>=0:
  endtoken='    close=_series(data.get("close"),"close")'
  end=s.find(endtoken,start)
  if end<0: raise RuntimeError('legacy orderbook dispatch end boundary missing')
  s=s[:start]+s[end:]
 return s,{'orderflow_dispatch_added':True,'iran_dispatch_added':True,'legacy_orderbook_dispatch_removed':start>=0}

def main():
 r={'code':'CODE144-CODE153','status':'RUNNING','database_modified':False,'migrations_added':False,'steps':{},'errors':[]}; originals={}
 try:
  if not ROOT.is_dir() or not SRC.is_dir(): raise RuntimeError(f'Project/source directory missing: {ROOT}')
  for p in TARGETS.values():
   if not p.is_file(): raise RuntimeError(f'Required file missing: {p}')
  BACKUP.mkdir(parents=True,exist_ok=False)
  for k,p in TARGETS.items(): originals[p]=p.read_bytes(); shutil.copy2(p,BACKUP/p.name)
  r['backup']=str(BACKUP); r['steps']['01_backup']='PASS'
  r['steps']['02_separate_orderflow_registry']=transform(TARGETS['registry'],registry_patch)
  r['steps']['03_repair_batch5_mother_alias']=transform(TARGETS['catalog'],catalog_patch)
  r['steps']['04_route_orderflow_and_iran']=transform(TARGETS['execution'],execution_patch)
  # compile relevant source modules
  mods=list(TARGETS.values())+[SRC/f'stage02_iran_batch{i}.py' for i in range(1,6)]+[SRC/'orderflow.py']
  for p in mods:
   if not p.is_file(): raise RuntimeError(f'Required module missing: {p}')
   compile(p.read_text(encoding='utf-8'),str(p),'exec')
  r['steps']['05_compile']={'status':'PASS','files':len(mods)}
  sys.path.insert(0,str(ROOT))
  reg=importlib.import_module('src.indicators.registry')
  cat=importlib.import_module('src.indicators.mother_catalog')
  exe=importlib.import_module('src.indicators.mother_execution')
  if len(reg.ORDERFLOW_FUNCTIONS)!=20: raise AssertionError(f'Expected 20 orderflow functions, got {len(reg.ORDERFLOW_FUNCTIONS)}')
  if set(reg.ORDERFLOW_FUNCTIONS)!=set(reg.ORDERFLOW_INDICATORS): raise AssertionError('Dedicated orderflow registry mismatch')
  r['steps']['06_orderflow_registry_20']='PASS'
  iran=set(reg.FUNCTIONS)&IRAN_KEYS
  if iran!=IRAN_KEYS: raise AssertionError(f'Iran registry incomplete: {sorted(IRAN_KEYS-iran)}')
  r['steps']['07_iran_registry_25']='PASS'
  mapped=cat.build_mapped_catalog(reg.CATALOG)
  iran_rows=[x for x in mapped if x['subgroup']=='2.10']
  missing=[x['exact_name'] for x in iran_rows if x['implementation_status']!='implemented']
  if len(iran_rows)!=25 or missing: raise AssertionError(f'Iran catalog mismatch rows={len(iran_rows)} missing={missing}')
  r['steps']['08_iran_mother_mapping_25']='PASS'
  # Runtime test: order book must use actual snapshot data; no OHLCV fallback.
  snap={'bids':[{'price':100.0,'size':30.0},{'price':99.0,'size':10.0}], 'asks':[{'price':101.0,'size':15.0},{'price':102.0,'size':5.0}], 'timestamp':'acceptance-test'}
  out=exe.calculate('ORDER_BOOK_IMBALANCE',{'snapshot':snap},levels=2)
  raw=out.get('indicator',out)
  if not isinstance(raw,dict) or raw.get('imbalance') is None: raise AssertionError(f'Orderbook output invalid: {out}')
  r['steps']['09_real_orderbook_snapshot_dispatch']='PASS'
  # Ensure insufficient temporal evidence is not upgraded to confirmed iceberg.
  iceberg=exe.calculate('ICEBERG_DETECTION',{'trades':[],'snapshot':snap})
  if not isinstance(iceberg,dict) or iceberg.get('status')!='insufficient_temporal_book_data':
   raise AssertionError(f'Iceberg evidence guard failed: {iceberg}')
  r['steps']['10_iceberg_evidence_guard']='PASS'
  reg.validate_registry()
  r['acceptance']={'orderflow_functions':len(reg.ORDERFLOW_FUNCTIONS),'iran_functions':len(iran),'iran_mother_rows':len(iran_rows),'orderbook_result':out,'iceberg_result':iceberg,'registry_validation':'PASS'}
  r['status']='PASS'; write_report(r)
  print('CODE144-CODE153: PASS'); print(f'BACKUP: {BACKUP}'); print(f'REPORT_JSON: {REPORT}'); print('DATABASE_MODIFIED: NO'); print('MIGRATION_ADDED: NO'); return 0
 except Exception as e:
  r['status']='FAIL'; r['errors'].append({'error':repr(e),'traceback':traceback.format_exc()})
  for p,b in originals.items():
   try:p.write_bytes(b)
   except Exception as re:r['errors'].append({'restore_error':str(p),'detail':repr(re)})
  r['rollback']='ORIGINAL_FILES_RESTORED' if originals else 'NO_FILES_CHANGED'
  try:write_report(r)
  except Exception:pass
  print('CODE144-CODE153: FAIL'); print(f'ERROR: {repr(e)}'); print(f'ROLLBACK: {r["rollback"]}'); print(f'BACKUP: {BACKUP if BACKUP.exists() else "NOT_CREATED"}'); print(f'REPORT_JSON: {REPORT}'); print('DATABASE_MODIFIED: NO'); print('MIGRATION_ADDED: NO'); return 1
if __name__=='__main__': raise SystemExit(main())
