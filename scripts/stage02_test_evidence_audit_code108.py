#!/usr/bin/env python3
"""Read-only Stage 02 callable-vs-test-evidence audit. No DB writes."""
from __future__ import annotations
import ast, json, sqlite3, sys
from pathlib import Path
from datetime import datetime, timezone

def _call_names(tree):
    names=set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f=node.func
            if isinstance(f, ast.Name): names.add(f.id.upper())
            elif isinstance(f, ast.Attribute): names.add(f.attr.upper())
    return names

def run(project):
    project=Path(project).resolve()
    db=project/"database"/"behzad_ai.sqlite3"
    if not db.is_file(): raise FileNotFoundError(db)
    sys.path.insert(0,str(project))
    from src.indicators.registry import FUNCTIONS
    with sqlite3.connect(f"file:{db}?mode=ro",uri=True) as con:
        con.row_factory=sqlite3.Row
        if con.execute("PRAGMA integrity_check").fetchone()[0]!="ok": raise RuntimeError("SQLite integrity check failed")
        if con.execute("PRAGMA foreign_key_check").fetchall(): raise RuntimeError("SQLite foreign-key check failed")
        refs=[dict(x) for x in con.execute("SELECT reference_id, implementation_key, implementation_status FROM mother_indicator_references ORDER BY reference_id")]
        defs=con.execute("SELECT COUNT(*) FROM indicator_definitions").fetchone()[0]
        reg=con.execute("SELECT COUNT(*) FROM mother_indicator_execution_registry").fetchone()[0]
    test_files=sorted((project/"tests").rglob("test_*.py"))
    test_call_names=set()
    parse_errors=[]
    for p in test_files:
        try: test_call_names |= _call_names(ast.parse(p.read_text(encoding="utf-8")))
        except Exception as e: parse_errors.append({"file":str(p.relative_to(project)),"error":str(e)})
    key_rows={}
    for row in refs:
        key=str(row.get("implementation_key") or "").upper()
        if not key: continue
        key_rows.setdefault(key,[]).append(row["reference_id"])
    callable_keys=sorted(k for k in key_rows if k in FUNCTIONS and callable(FUNCTIONS[k]))
    not_callable=sorted(k for k in key_rows if k not in FUNCTIONS or not callable(FUNCTIONS.get(k)))
    directly_seen=sorted(k for k in callable_keys if k in test_call_names)
    not_seen=sorted(set(callable_keys)-set(directly_seen))
    duplicates={k:v for k,v in sorted(key_rows.items()) if len(v)>1}
    status={}
    for r in refs: status[str(r.get("implementation_status") or "unknown")]=status.get(str(r.get("implementation_status") or "unknown"),0)+1
    report={
      "audit":"STAGE02_CALLABLE_AND_TEST_EVIDENCE_CODE108",
      "generated_at":datetime.now(timezone.utc).isoformat(),
      "database_read_only":True,
      "database_integrity":"ok",
      "foreign_key_errors":0,
      "mother_reference_count":len(refs),
      "status_counts":status,
      "indicator_definition_count":defs,
      "execution_registry_rows":reg,
      "unique_implementation_keys":len(key_rows),
      "duplicate_keys_preserved":duplicates,
      "callable_unique_keys":len(callable_keys),
      "not_callable_keys":not_callable,
      "keys_with_direct_test_call_name_evidence":directly_seen,
      "keys_without_direct_test_call_name_evidence":not_seen,
      "test_files_count":len(test_files),
      "test_ast_parse_errors":parse_errors,
      "interpretation":"AST call-name matches are static evidence only, not proof of correct numerical assertions. Missing matches are not proof that no test exists; indirect/parameterized tests may be missed.",
      "live_data_validation":"NOT_ESTABLISHED_BY_THIS_AUDIT",
      "trading_signals":"NONE"
    }
    out=project/"reports"; out.mkdir(exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    jp=out/f"STAGE02_TEST_EVIDENCE_CODE108_{stamp}.json"
    tp=out/f"STAGE02_TEST_EVIDENCE_CODE108_{stamp}.txt"
    jp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    tp.write_text("\n".join(f"{k}: {json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v}" for k,v in report.items())+"\n",encoding="utf-8")
    report["json_report"]=str(jp); report["text_report"]=str(tp)
    return report


if __name__ == "__main__":
    project = Path(__file__).resolve().parents[1]
    result = run(project)
    print("STAGE02_TEST_EVIDENCE_CODE108: COMPLETE")
    print(f"MOTHER_REFERENCES: {result['mother_reference_count']}")
    print(f"STATUS_COUNTS: {result['status_counts']}")
    print(f"UNIQUE_IMPLEMENTATION_KEYS: {result['unique_implementation_keys']}")
    print(f"CALLABLE_UNIQUE_KEYS: {result['callable_unique_keys']}")
    print(f"NOT_CALLABLE_KEYS: {len(result['not_callable_keys'])}")
    print(f"DIRECT_TEST_CALL_NAME_MATCHES: {len(result['keys_with_direct_test_call_name_evidence'])}")
    print(f"WITHOUT_DIRECT_TEST_CALL_NAME_MATCH: {len(result['keys_without_direct_test_call_name_evidence'])}")
    print(f"TEST_FILES: {result['test_files_count']}")
    print(f"AST_PARSE_ERRORS: {len(result['test_ast_parse_errors'])}")
    print("DATABASE_MODIFIED: NO")
    print("MIGRATION_ADDED: NO")
    print("LIVE_DATA_VALIDATION: NOT_ESTABLISHED")
    print(f"JSON_REPORT: {result['json_report']}")
    print(f"TEXT_REPORT: {result['text_report']}")
