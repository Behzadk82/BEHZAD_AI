#!/usr/bin/env python3
"""Read-only exact mother-reference to callable-registry reconciliation."""
from pathlib import Path
from datetime import datetime, timezone
import sqlite3, sys, json, re

ALIASES = {
 "VORTEX_INDICATOR":["VORTEX"],
 "LINEAR_REGRESSION":["LINEAR_REGRESSION_INDICATOR","LINEAR_REGRESSION"],
 "STOCHASTIC_OSCILLATOR":["STOCHASTIC"],
 "RELATIVE_VIGOR_INDEX_RVI":["RVI"],
 "CHANDE_MOMENTUM_OSCILLATOR_CMO":["CMO"],
 "STANDARD_DEVIATION":["STDDEV","STD_DEV","STANDARD_DEVIATION_INDICATOR","STDEV"],
 "ELDER_RAY":["ELDER_RAY"],
 "RMI":["RMI"],
 "KELTNER":["KELTNER"],
 "DONCHIAN":["DONCHIAN"],
 "VORTEX":["VORTEX"],
 "STOCHASTIC":["STOCHASTIC"],
 "RVI":["RVI"],
 "CMO":["CMO"]
}
def norm(s):
 return re.sub(r"[^A-Z0-9]+","_",str(s or "").upper()).strip("_")

def run(project):
 project=Path(project).resolve()
 db=project/"database"/"behzad_ai.sqlite3"
 if not db.is_file(): raise FileNotFoundError(db)
 sys.path.insert(0,str(project))
 from src.indicators.registry import FUNCTIONS
 with sqlite3.connect(f"file:{db}?mode=ro",uri=True) as con:
  con.row_factory=sqlite3.Row
  integrity=con.execute("PRAGMA integrity_check").fetchone()[0]
  fk=len(con.execute("PRAGMA foreign_key_check").fetchall())
  cols=[x["name"] for x in con.execute("PRAGMA table_info(mother_indicator_references)")]
  needed=["reference_id","implementation_key","implementation_status"]
  if not all(c in cols for c in needed): raise RuntimeError(f"Unexpected mother_indicator_references schema: {cols}")
  name_col=next((x for x in ["exact_name","mother_name","indicator_name","name"] if x in cols),None)
  selected=needed+([name_col] if name_col else [])
  refs=[dict(x) for x in con.execute("SELECT "+",".join('"'+x+'"' for x in selected)+" FROM mother_indicator_references ORDER BY reference_id")]
 rows=[]
 for r in refs:
  key=norm(r.get("implementation_key"))
  fn=FUNCTIONS.get(key)
  rows.append({"reference_id":r["reference_id"],"name":r.get(name_col) if name_col else None,
   "implementation_key":key or None,"status":r["implementation_status"],
   "callable":callable(fn)})
 key_index={norm(k):callable(v) for k,v in FUNCTIONS.items()}
 targets=[]
 for target,candidates in ALIASES.items():
  matches=[]
  for r in rows:
   n=norm(r.get("name"))
   k=norm(r.get("implementation_key"))
   if target in (n,k) or target in candidates or any(c in (n,k) for c in candidates):
    if target in (n,k) or k in candidates or n in candidates:
     matches.append(r)
  candidate_status=[]
  for c in candidates:
   candidate_status.append({"candidate_key":c,"exists_in_FUNCTIONS":c in key_index,"callable":key_index.get(c,False)})
  targets.append({"requested_name":target,"candidate_keys":candidate_status,"matching_mother_references":matches})
 report={"audit":"STAGE02_MOTHER_TO_CALLABLE_RECONCILIATION_CODE110",
  "generated_at":datetime.now(timezone.utc).isoformat(),"database_read_only":True,
  "database_integrity":integrity,"foreign_key_errors":fk,
  "mother_reference_count":len(rows),
  "status_counts":{s:sum(1 for x in rows if x["status"]==s) for s in sorted(set(x["status"] for x in rows))},
  "callable_references":sum(x["callable"] for x in rows),
  "not_callable_references":[x for x in rows if not x["callable"]],
  "unique_function_registry_keys":len(FUNCTIONS),
  "targets":targets,
  "interpretation":"Exact mapping reconciliation only; callable status does not prove numerical correctness or test coverage.",
  "live_data_validation":"NOT_ESTABLISHED","trading_signals":"NONE"}
 out=project/"reports"; out.mkdir(exist_ok=True)
 stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
 jp=out/f"STAGE02_MOTHER_CALLABLE_RECONCILIATION_CODE110_{stamp}.json"
 tp=out/f"STAGE02_MOTHER_CALLABLE_RECONCILIATION_CODE110_{stamp}.txt"
 jp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
 lines=[f"{k}: {json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v}" for k,v in report.items()]
 tp.write_text("\n".join(lines)+"\n",encoding="utf-8")
 report["json_report"]=str(jp); report["text_report"]=str(tp)
 return report

if __name__=="__main__":
 p=Path(__file__).resolve().parents[1]
 r=run(p)
 print("STAGE02_MOTHER_CALLABLE_RECONCILIATION_CODE110: COMPLETE")
 print(f"DATABASE_INTEGRITY: {r['database_integrity']}")
 print(f"FOREIGN_KEY_ERRORS: {r['foreign_key_errors']}")
 print(f"MOTHER_REFERENCES: {r['mother_reference_count']}")
 print(f"CALLABLE_REFERENCES: {r['callable_references']}")
 print(f"NOT_CALLABLE_REFERENCES: {len(r['not_callable_references'])}")
 for x in r["targets"]:
  found=",".join(str(y["reference_id"]) for y in x["matching_mother_references"]) or "NONE"
  callable_keys=",".join(y["candidate_key"] for y in x["candidate_keys"] if y["callable"]) or "NONE"
  print(f"{x['requested_name']}: REFS={found} CALLABLE_CANDIDATES={callable_keys}")
 print("DATABASE_MODIFIED: NO")
 print("MIGRATION_ADDED: NO")
 print("LIVE_DATA_VALIDATION: NOT_ESTABLISHED")
 print(f"JSON_REPORT: {r['json_report']}")
 print(f"TEXT_REPORT: {r['text_report']}")
