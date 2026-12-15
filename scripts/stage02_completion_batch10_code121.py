import ast
import json
import sqlite3
import importlib
import inspect
import hashlib
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database" / "behzad_ai.sqlite3"
SRC = ROOT / "src"
TESTS = ROOT / "tests"
REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)

R = {
    "code": 121,
    "batch": "STAGE02_COMPLETION_BATCH10",
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "database_modified": False,
    "migration_added": False,
    "steps": [],
    "errors": [],
    "tables": [],
    "mother_tables": [],
    "references": [],
    "duplicates": {},
    "functions": [],
    "registries": [],
    "test_evidence": [],
    "source_evidence": [],
    "documentation": []
}

def step(n, name, status, details=None):
    R["steps"].append({
        "step": n,
        "name": name,
        "status": status,
        "details": details
    })

def norm(x):
    return "".join(c.lower() for c in str(x) if c.isalnum())

# 1. Project structure
required = [
    ROOT / "src",
    ROOT / "tests",
    ROOT / "database",
    ROOT / "scripts",
    ROOT / "reports"
]
missing = [str(p.relative_to(ROOT)) for p in required if not p.exists()]
step(1, "PROJECT_STRUCTURE", "PASS" if not missing else "FAIL",
     {"missing": missing, "root": str(ROOT)})

# 2. Read-only database inspection
conn = None
if DB.exists():
    try:
        conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk = conn.execute("PRAGMA foreign_key_check").fetchall()
        step(2, "DATABASE_INTEGRITY_READ_ONLY",
             "PASS" if integrity == "ok" and not fk else "FAIL",
             {"integrity": integrity, "foreign_key_errors": len(fk)})
    except Exception as e:
        R["errors"].append({"step": 2, "error": repr(e)})
        step(2, "DATABASE_INTEGRITY_READ_ONLY", "ERROR", repr(e))
else:
    step(2, "DATABASE_INTEGRITY_READ_ONLY", "NOT_FOUND", str(DB))

# 3. Database table and schema inventory
if conn:
    try:
        names = [
            x[0] for x in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
        for name in names:
            cols = [
                dict(row) for row in conn.execute(
                    f'PRAGMA table_info("{name.replace(chr(34), chr(34)*2)}")'
                )
            ]
            R["tables"].append({
                "name": name,
                "columns": [c["name"] for c in cols]
            })
            low = name.lower()
            if any(k in low for k in (
                "indicator", "mother", "execution", "registry", "definition"
            )):
                R["mother_tables"].append({
                    "name": name,
                    "columns": [c["name"] for c in cols]
                })
        step(3, "DATABASE_SCHEMA_INVENTORY", "PASS",
             {"table_count": len(names),
              "candidate_stage02_tables": len(R["mother_tables"])})
    except Exception as e:
        R["errors"].append({"step": 3, "error": repr(e)})
        step(3, "DATABASE_SCHEMA_INVENTORY", "ERROR", repr(e))
else:
    step(3, "DATABASE_SCHEMA_INVENTORY", "SKIPPED")

# 4. Mother reference inventory and status reconciliation
if conn:
    for table in R["mother_tables"]:
        try:
            cols = table["columns"]
            count = conn.execute(
                f'SELECT COUNT(*) FROM "{table["name"]}"'
            ).fetchone()[0]
            table_result = {"table": table["name"], "row_count": count}
            id_col = next((c for c in cols if norm(c) in (
                "referenceid", "motherreferenceid", "refid"
            )), None)
            status_col = next((c for c in cols if norm(c) in (
                "implementationstatus", "status"
            )), None)
            key_col = next((c for c in cols if norm(c) in (
                "implementationkey", "executionkey", "functionkey"
            )), None)
            if id_col:
                rows = conn.execute(
                    f'SELECT * FROM "{table["name"]}"'
                ).fetchall()
                refs = []
                for row in rows:
                    d = dict(row)
                    refs.append({
                        "reference_id": d.get(id_col),
                        "status": d.get(status_col) if status_col else None,
                        "implementation_key": d.get(key_col) if key_col else None
                    })
                table_result["reference_rows"] = len(refs)
                table_result["sample"] = refs[:5]
                R["references"].extend(refs)
            table["inventory"] = table_result
        except Exception as e:
            R["errors"].append({"table": table["name"], "error": repr(e)})

    step(4, "MOTHER_REFERENCE_INVENTORY", "PASS",
         {"candidate_tables": len(R["mother_tables"]),
          "reference_rows_found": len(R["references"])})
else:
    step(4, "MOTHER_REFERENCE_INVENTORY", "SKIPPED")

# 5. Duplicate reference and implementation-key preservation
by_ref = {}
by_key = {}
for item in R["references"]:
    ref = item.get("reference_id")
    key = item.get("implementation_key")
    if ref:
        by_ref.setdefault(str(ref), []).append(item)
    if key:
        by_key.setdefault(str(key), []).append(str(ref))

R["duplicates"] = {
    "duplicate_reference_ids": {
        k: v for k, v in by_ref.items() if len(v) > 1
    },
    "shared_implementation_keys": {
        k: v for k, v in by_key.items() if len(v) > 1
    }
}
step(5, "DUPLICATE_ID_PRESERVATION_AUDIT", "PASS",
     {"duplicate_reference_ids": len(R["duplicates"]["duplicate_reference_ids"]),
      "shared_implementation_keys": len(R["duplicates"]["shared_implementation_keys"])})

# 6. Python function and registry discovery
registry_names = (
    "FUNCTIONS", "INDICATOR_REGISTRY", "EXECUTION_REGISTRY",
    "MOTHER_REGISTRY", "REGISTRY"
)
for path in SRC.rglob("*.py"):
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        rel = path.relative_to(ROOT).with_suffix("")
        parts = list(rel.parts)
        if parts[-1] == "__init__":
            parts.pop()
        module_name = ".".join(parts)

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                R["functions"].append({
                    "name": node.name,
                    "module": module_name,
                    "file": str(path.relative_to(ROOT)),
                    "line": node.lineno
                })
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Name) and target.id in registry_names:
                        R["registries"].append({
                            "name": target.id,
                            "module": module_name,
                            "file": str(path.relative_to(ROOT)),
                            "line": node.lineno
                        })
    except Exception as e:
        R["errors"].append({"file": str(path), "error": repr(e)})

step(6, "CALLABLE_AND_REGISTRY_SOURCE_SCAN", "PASS",
     {"python_functions": len(R["functions"]),
      "registry_definitions": len(R["registries"])})

# 7. Runtime callable checks for discovered indicator functions
indicator_terms = (
    "vortex", "linear_regression", "stochastic", "rvi", "cmo",
    "elder_ray", "rmi", "keltner", "donchian", "rolling_std",
    "nvi", "pvi", "volume_roc", "support_resistance",
    "market_structure", "iceberg"
)
seen = set()
for item in R["functions"]:
    name = item["name"]
    if not any(term in name.lower() for term in indicator_terms):
        continue
    identity = (item["module"], name)
    if identity in seen:
        continue
    seen.add(identity)
    runtime = dict(item)
    try:
        module = importlib.import_module(item["module"])
        fn = getattr(module, name, None)
        runtime["callable"] = callable(fn)
        runtime["signature"] = str(inspect.signature(fn)) if callable(fn) else None
    except Exception as e:
        runtime["callable"] = False
        runtime["import_error"] = repr(e)
    R["source_evidence"].append(runtime)

step(7, "INDICATOR_RUNTIME_CALLABILITY", "PASS",
     {"functions_checked": len(R["source_evidence"]),
      "callable": sum(x.get("callable") is True for x in R["source_evidence"]),
      "not_callable": sum(x.get("callable") is False for x in R["source_evidence"])})

# 8. Test evidence scan
if TESTS.exists():
    for path in TESTS.rglob("*.py"):
        try:
            source = path.read_text(encoding="utf-8")
            for line_no, line in enumerate(source.splitlines(), 1):
                low = line.lower()
                if any(term in low for term in indicator_terms):
                    R["test_evidence"].append({
                        "file": str(path.relative_to(ROOT)),
                        "line": line_no,
                        "text": line.strip()[:240]
                    })
        except Exception as e:
            R["errors"].append({"test_file": str(path), "error": repr(e)})

step(8, "INDICATOR_TEST_EVIDENCE_SCAN", "PASS",
     {"matching_test_lines": len(R["test_evidence"]),
      "warning": "Lexical matches do not prove independent numerical validation."})

# 9. Data-source readiness for Iran-specific and order-flow indicators
source_terms = (
    "order_book", "market_watch", "tsetmc", "trade", "time_sales",
    "tick", "codal", "real_buy", "legal_buy", "shareholder",
    "iceberg", "bid", "ask"
)
source_hits = []
for path in SRC.rglob("*.py"):
    try:
        for line_no, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), 1
        ):
            if any(term in line.lower() for term in source_terms):
                source_hits.append({
                    "file": str(path.relative_to(ROOT)),
                    "line": line_no,
                    "text": line.strip()[:200]
                })
    except Exception as e:
        R["errors"].append({"source_file": str(path), "error": repr(e)})

step(9, "REAL_SOURCE_AND_ORDERFLOW_READINESS_SCAN", "PASS",
     {"source_code_matches": len(source_hits),
      "warning": "Source-code matches do not prove live provider connectivity."})
R["source_code_matches"] = source_hits

# 10. Documentation and final status
for name in (
    "README.md", "ROADMAP.md", "PROJECT_STATUS.md",
    "PHASE_STATUS.md", "MASTER_TASK_LIST.md"
):
    path = ROOT / name
    R["documentation"].append({
        "file": name,
        "exists": path.exists(),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()
        if path.exists() else None
    })

step(10, "PROJECT_DOCUMENTATION_INVENTORY", "PASS",
     {"documents_found": sum(x["exists"] for x in R["documentation"]),
      "documents_expected": len(R["documentation"])})

stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
json_path = REPORTS / f"STAGE02_COMPLETION_BATCH10_CODE121_{stamp}.json"
txt_path = REPORTS / f"STAGE02_COMPLETION_BATCH10_CODE121_{stamp}.txt"

payload = json.dumps(R, ensure_ascii=False, indent=2, default=str)
json_path.write_text(payload, encoding="utf-8")
txt_path.write_text(payload, encoding="utf-8")

print("STAGE02_COMPLETION_BATCH10_CODE121: COMPLETE")
for item in R["steps"]:
    print(f'{item["step"]:02d}. {item["name"]}: {item["status"]}')
print("MOTHER_REFERENCE_ROWS:", len(R["references"]))
print("INDICATOR_FUNCTIONS_CHECKED:", len(R["source_evidence"]))
print("CALLABLE_FUNCTIONS:", sum(x.get("callable") is True for x in R["source_evidence"]))
print("TEST_EVIDENCE_LINES:", len(R["test_evidence"]))
print("REGISTRY_DEFINITIONS:", len(R["registries"]))
print("ERRORS:", len(R["errors"]))
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:", json_path)
print("TEXT_REPORT:", txt_path)

if conn:
    conn.close()
