#!/usr/bin/env python3
"""Read-only forensic inspection of the indicator execution registry and ROLLING_STD wiring."""
from pathlib import Path
import ast, json, re, sys
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"reports"
OUT.mkdir(exist_ok=True)
patterns=("FUNCTIONS", "ROLLING_STD", "rolling_std", "mother_execution", "execution_registry")
hits=[]
parse_errors=[]
for folder in (ROOT/"src", ROOT/"tests"):
    if not folder.exists(): continue
    for p in folder.rglob("*.py"):
        try:
            src=p.read_text(encoding="utf-8")
        except Exception as e:
            continue
        rel=str(p.relative_to(ROOT))
        if any(x.lower() in src.lower() for x in patterns):
            lines=src.splitlines()
            for i,line in enumerate(lines,1):
                if any(x.lower() in line.lower() for x in patterns):
                    hits.append({"file":rel,"line":i,"text":line.strip()[:300]})
        try: ast.parse(src, filename=rel)
        except Exception as e: parse_errors.append({"file":rel,"error":str(e)})
# inspect likely registry modules by importing safely
modules={}
for name in ("src.indicators.advanced","src.indicators.mother_execution",
             "src.indicators.registry","src.indicators"):
    try:
        mod=__import__(name,fromlist=["*"])
        info={"file":getattr(mod,"__file__",None),"symbols":[]}
        for key,val in vars(mod).items():
            if key.upper()=="FUNCTIONS" or ("ROLLING_STD" in key.upper()):
                info["symbols"].append({"name":key,"type":type(val).__name__,
                    "callable":callable(val),"repr":repr(val)[:500]})
        modules[name]=info
    except Exception as e: modules[name]={"import_error":repr(e)}
# inspect AST definitions/assignments that define or reference registry wiring
ast_hits=[]
for p in (ROOT/"src").rglob("*.py") if (ROOT/"src").exists() else []:
    try: tree=ast.parse(p.read_text(encoding="utf-8"))
    except Exception: continue
    for node in ast.walk(tree):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            name=node.name
            if "function" in name.lower() or "registry" in name.lower() or "rolling_std" in name.lower():
                ast_hits.append({"file":str(p.relative_to(ROOT)),"line":node.lineno,"kind":type(node).__name__,"name":name})
        elif isinstance(node,(ast.Assign,ast.AnnAssign)):
            targets=node.targets if isinstance(node,ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t,ast.Name) and (t.id.upper()=="FUNCTIONS" or "ROLLING_STD" in t.id.upper()):
                    ast_hits.append({"file":str(p.relative_to(ROOT)),"line":node.lineno,"kind":"assignment","name":t.id})
report={"audit":"STAGE02_CODE114_REGISTRY_FORENSICS","project":str(ROOT),
        "module_inspection":modules,"source_hits":hits,"ast_registry_definitions":ast_hits,
        "ast_parse_errors":parse_errors,"database_modified":False,"migration_added":False}
stamp=__import__("datetime").datetime.now().strftime("%Y%m%dT%H%M%S")
jp=OUT/f"STAGE02_CODE114_REGISTRY_FORENSICS_{stamp}.json"
tp=OUT/f"STAGE02_CODE114_REGISTRY_FORENSICS_{stamp}.txt"
jp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
with tp.open("w",encoding="utf-8") as f:
    f.write("STAGE02_CODE114_REGISTRY_FORENSICS: COMPLETE\n")
    f.write(f"MODULES_INSPECTED: {len(modules)}\n")
    for n,v in modules.items(): f.write(f"\nMODULE {n}: {json.dumps(v,ensure_ascii=False)}\n")
    f.write(f"\nSOURCE_HITS: {len(hits)}\n")
    for h in hits: f.write(f'{h["file"]}:{h["line"]}: {h["text"]}\n')
    f.write(f"\nAST_REGISTRY_DEFINITIONS: {len(ast_hits)}\n")
    for h in ast_hits: f.write(f'{h["file"]}:{h["line"]}: {h["kind"]} {h["name"]}\n')
    f.write(f"\nAST_PARSE_ERRORS: {len(parse_errors)}\n")
    f.write("DATABASE_MODIFIED: NO\nMIGRATION_ADDED: NO\n")
print("STAGE02_CODE114_REGISTRY_FORENSICS: COMPLETE")
print("MODULES_INSPECTED:",len(modules))
print("SOURCE_HITS:",len(hits))
print("AST_REGISTRY_DEFINITIONS:",len(ast_hits))
print("AST_PARSE_ERRORS:",len(parse_errors))
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:",jp)
print("TEXT_REPORT:",tp)
