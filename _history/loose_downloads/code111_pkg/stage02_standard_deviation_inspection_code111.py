#!/usr/bin/env python3
"""Read-only deep inspection of Standard Deviation mother reference and registry names."""
from pathlib import Path
from datetime import datetime, timezone
import sqlite3, sys, json, re, inspect

def norm(s): return re.sub(r"[^A-Z0-9]+","_",str(s or "").upper()).strip("_")
def run(project):
 project=Path(project).resolve()
 db=project/"database"/"behzad_ai.sqlite3"
 if not db.is_file(): raise FileNotFoundError(db)
 sys.path.insert(0,str(project))
 from src.indicators.registry import FUNCTIONS
 from src.indicators.mother_catalog import mother_catalog
 with sqlite3.connect(f"file:{db}?mode=ro",uri=True) as con:
  con.row_factory=sqlite3.Row
  integrity=con.execute("PRAGMA integrity_check").fetchone()[0]
  fk=len(con.execute("PRAGMA foreign_key_check").fetchall())
  cols=[x["name"] for x in con.execute("PRAGMA table_info(mother_indicator_references)")]
  row=dict(con.execute("SELECT * FROM mother_indicator_references WHERE reference_id=?",
                       ("01.2.3.013",)).fetchone() or {})
 catalog=mother_catalog()
 catalog_hits=[]
 if isinstance(catalog,dict):
  iterable=catalog.items()
 else:
  iterable=enumerate(catalog)
 for k,v in iterable:
  blob=norm(str(k)+" "+str(v))
  if "STANDARD" in blob or "DEVIATION" in blob or "STDDEV" in blob or "STDEV" in blob:
   catalog_hits.append({"catalog_key":str(k),"value_repr":repr(v)[:1500]})
 function_hits=[]
 for k,fn in FUNCTIONS.items():
  nk=norm(k)
  if any(t in nk for t in ["STANDARD","DEVIATION","STDDEV","STDEV","STD"]):
   item={"key":k,"callable":callable(fn)}
   if callable(fn):
    try:
     item["signature"]=str(inspect.signature(fn))
     item["module"]=getattr(fn,"__module__",None)
     item["source_file"]=str(Path(inspect.getsourcefile(fn)).resolve().relative_to(project))
     item["source_line"]=inspect.getsourcelines(fn)[1]
    except Exception as e:item["inspect_error"]=str(e)
   function_hits.append(item)
 report={"audit":"STAGE02_STANDARD_DEVIATION_DEEP_INSPECTION_CODE111",
  "generated_at":datetime.now(timezone.utc).isoformat(),"database_read_only":True,
  "database_integrity":integrity,"foreign_key_errors":fk,
  "mother_reference_table_columns":cols,"target_reference_row":row,
  "matching_mother_catalog_entries":catalog_hits,
  "matching_function_registry_entries":function_hits,
  "function_registry_total":len(FUNCTIONS),
  "interpretation":"Discovery only. No function is treated as equivalent unless the reference mapping and source implementation support it.",
  "live_data_validation":"NOT_ESTABLISHED","trading_signals":"NONE"}
 out=project/"reports";out.mkdir(exist_ok=True)
 stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
 jp=out/f"STAGE02_STANDARD_DEVIATION_INSPECTION_CODE111_{stamp}.json"
 tp=out/f"STAGE02_STANDARD_DEVIATION_INSPECTION_CODE111_{stamp}.txt"
 jp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
 tp.write_text("\n".join(f"{k}: {json.dumps(v,ensure_ascii=False)}" for k,v in report.items())+"\n",encoding="utf-8")
 report["json_report"]=str(jp);report["text_report"]=str(tp)
 return report
if __name__=="__main__":
 p=Path(__file__).resolve().parents[1];r=run(p)
 print("STAGE02_STANDARD_DEVIATION_INSPECTION_CODE111: COMPLETE")
 print(f"DATABASE_INTEGRITY: {r['database_integrity']}")
 print(f"FOREIGN_KEY_ERRORS: {r['foreign_key_errors']}")
 print(f"TARGET_REFERENCE_ROW: {json.dumps(r['target_reference_row'],ensure_ascii=False)}")
 print(f"CATALOG_MATCHES: {len(r['matching_mother_catalog_entries'])}")
 for x in r["matching_mother_catalog_entries"]:print("CATALOG:",json.dumps(x,ensure_ascii=False))
 print(f"FUNCTION_MATCHES: {len(r['matching_function_registry_entries'])}")
 for x in r["matching_function_registry_entries"]:print("FUNCTION:",json.dumps(x,ensure_ascii=False))
 print("DATABASE_MODIFIED: NO")
 print("MIGRATION_ADDED: NO")
 print("LIVE_DATA_VALIDATION: NOT_ESTABLISHED")
 print(f"JSON_REPORT: {r['json_report']}")
 print(f"TEXT_REPORT: {r['text_report']}")
