#!/usr/bin/env python3
"""Read-only runtime inventory for Stage 02 indicators. Does not calculate trading signals."""
from pathlib import Path
import ast, inspect, json, sqlite3, sys
from datetime import datetime, timezone

TARGETS = [
 "VORTEX", "VORTEX_INDICATOR", "LINEAR_REGRESSION", "LINEAR_REGRESSION_INDICATOR",
 "STOCHASTIC", "STOCHASTIC_OSCILLATOR", "RVI", "RELATIVE_VIGOR_INDEX_RVI",
 "CMO", "CHANDE_MOMENTUM_OSCILLATOR_CMO",
 "ELDER_RAY", "RMI", "KELTNER", "DONCHIAN", "STANDARD_DEVIATION"
]

def _test_names(tests_dir):
    found={}
    errors=[]
    for p in sorted(Path(tests_dir).rglob("test_*.py")):
        try:
            tree=ast.parse(p.read_text(encoding="utf-8"))
            calls=set()
            for n in ast.walk(tree):
                if isinstance(n,ast.Call):
                    f=n.func
                    if isinstance(f,ast.Name): calls.add(f.id.upper())
                    elif isinstance(f,ast.Attribute): calls.add(f.attr.upper())
            for name in calls: found.setdefault(name,[]).append(str(p))
        except Exception as e: errors.append({"file":str(p),"error":str(e)})
    return found,errors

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
        refs=[dict(r) for r in con.execute(
          "SELECT reference_id, exact_name, implementation_key, implementation_status "
          "FROM mother_indicator_references ORDER BY reference_id")]
    calls,parse_errors=_test_names(project/"tests")
    entries=[]
    for key in TARGETS:
        fn=FUNCTIONS.get(key)
        aliases=[r for r in refs if str(r.get("implementation_key") or "").upper()==key]
        item={"key":key,"callable":callable(fn),"reference_ids":[r["reference_id"] for r in aliases],
              "reference_statuses":sorted(set(r["implementation_status"] for r in aliases))}
        if callable(fn):
            try:
                item["signature"]=str(inspect.signature(fn))
                item["module"]=getattr(fn,"__module__",None)
                item["source_file"]=str(Path(inspect.getsourcefile(fn)).resolve().relative_to(project))
                item["source_line"]=inspect.getsourcelines(fn)[1]
            except Exception as e: item["introspection_error"]=str(e)
        item["test_call_name_match_files"]=sorted(set(calls.get(key,[])))
        entries.append(item)
    report={
      "audit":"STAGE02_TARGETED_RUNTIME_INVENTORY_CODE109",
      "generated_at":datetime.now(timezone.utc).isoformat(),
      "database_read_only":True,"database_integrity":integrity,"foreign_key_errors":fk,
      "targets":entries,"test_files_count":len(list((project/"tests").rglob("test_*.py"))),
      "test_ast_parse_errors":parse_errors,
      "interpretation":"Inventory/signature/source and lexical test-call matches only. This is not numerical correctness proof.",
      "live_data_validation":"NOT_ESTABLISHED","trading_signals":"NONE"
    }
    out=project/"reports"; out.mkdir(exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    jp=out/f"STAGE02_TARGETED_INVENTORY_CODE109_{stamp}.json"
    tp=out/f"STAGE02_TARGETED_INVENTORY_CODE109_{stamp}.txt"
    jp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=[f"{k}: {v}" for k,v in report.items() if k!="targets"]
    for x in entries: lines.append("TARGET: "+json.dumps(x,ensure_ascii=False))
    tp.write_text("\n".join(lines)+"\n",encoding="utf-8")
    report["json_report"]=str(jp); report["text_report"]=str(tp)
    return report

if __name__=="__main__":
    project=Path(__file__).resolve().parents[1]
    r=run(project)
    print("STAGE02_TARGETED_INVENTORY_CODE109: COMPLETE")
    print(f"DATABASE_INTEGRITY: {r['database_integrity']}")
    print(f"FOREIGN_KEY_ERRORS: {r['foreign_key_errors']}")
    for x in r["targets"]:
        print(f"{x['key']}: CALLABLE={x['callable']} SIGNATURE={x.get('signature','N/A')} TEST_MATCH_FILES={len(x['test_call_name_match_files'])}")
    print(f"TEST_FILES: {r['test_files_count']}")
    print(f"AST_PARSE_ERRORS: {len(r['test_ast_parse_errors'])}")
    print("DATABASE_MODIFIED: NO")
    print("MIGRATION_ADDED: NO")
    print("LIVE_DATA_VALIDATION: NOT_ESTABLISHED")
    print(f"JSON_REPORT: {r['json_report']}")
    print(f"TEXT_REPORT: {r['text_report']}")
