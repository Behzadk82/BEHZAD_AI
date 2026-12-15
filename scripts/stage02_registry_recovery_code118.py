import ast
import json
import importlib
import inspect
import traceback
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path.cwd()
SRC = ROOT / "src"
REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)

result = {
    "audit": "STAGE02_REGISTRY_RECOVERY_CODE118",
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "database_modified": False,
    "migration_added": False,
    "definitions": [],
    "registries": [],
    "imports": [],
    "errors": []
}

def module_name(path):
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)

for path in SRC.rglob("*.py"):
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        mod = module_name(path)

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.lower() in {
                    "rolling_std", "_rolling_std",
                    "standard_deviation"
                }:
                    result["definitions"].append({
                        "name": node.name,
                        "module": mod,
                        "file": str(path),
                        "line": node.lineno,
                        "args": [
                            a.arg for a in node.args.args
                        ]
                    })

            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = (
                    node.targets
                    if isinstance(node, ast.Assign)
                    else [node.target]
                )
                for target in targets:
                    if isinstance(target, ast.Name):
                        name = target.id
                        if any(x in name.upper() for x in (
                            "FUNCTION", "REGISTRY", "INDICATOR",
                            "EXECUTION", "MOTHER"
                        )):
                            result["registries"].append({
                                "name": name,
                                "module": mod,
                                "file": str(path),
                                "line": node.lineno
                            })

        if "ROLLING_STD" in source.upper() or "rolling_std" in source:
            result["imports"].append({
                "module": mod,
                "file": str(path),
                "matches": [
                    line.strip()[:300]
                    for line in source.splitlines()
                    if "ROLLING_STD" in line.upper()
                    or "rolling_std" in line
                ][:30]
            })

    except Exception as exc:
        result["errors"].append({
            "file": str(path),
            "error": repr(exc)
        })

for definition in result["definitions"]:
    mod = definition["module"]
    name = definition["name"]
    try:
        module = importlib.import_module(mod)
        fn = getattr(module, name, None)
        definition["import_callable"] = callable(fn)
        definition["runtime_signature"] = (
            str(inspect.signature(fn)) if callable(fn) else None
        )
        if callable(fn):
            definition["runtime_source_file"] = inspect.getfile(fn)
            definition["runtime_source_line"] = inspect.getsourcelines(fn)[1]
    except Exception as exc:
        definition["import_error"] = repr(exc)

for registry in result["registries"]:
    try:
        module = importlib.import_module(registry["module"])
        value = getattr(module, registry["name"], None)
        registry["runtime_type"] = type(value).__name__
        registry["contains_rolling_std"] = (
            isinstance(value, dict) and "ROLLING_STD" in value
        )
        if registry["contains_rolling_std"]:
            entry = value["ROLLING_STD"]
            registry["rolling_std_entry_type"] = type(entry).__name__
            registry["rolling_std_entry_repr"] = repr(entry)[:1000]
            registry["rolling_std_entry_callable"] = callable(entry)
    except Exception as exc:
        registry["import_error"] = repr(exc)

stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
json_path = REPORTS / f"STAGE02_REGISTRY_RECOVERY_CODE118_{stamp}.json"
text_path = REPORTS / f"STAGE02_REGISTRY_RECOVERY_CODE118_{stamp}.txt"

json_path.write_text(
    json.dumps(result, ensure_ascii=False, indent=2, default=str),
    encoding="utf-8"
)
text_path.write_text(
    json.dumps(result, ensure_ascii=False, indent=2, default=str),
    encoding="utf-8"
)

print("STAGE02_REGISTRY_RECOVERY_CODE118: COMPLETE")
print("ROLLING_STD_DEFINITIONS:", len(result["definitions"]))
for item in result["definitions"]:
    print("DEFINITION:", json.dumps(item, ensure_ascii=False))
print("REGISTRY_CANDIDATES:", len(result["registries"]))
for item in result["registries"]:
    if item.get("contains_rolling_std") or "import_error" in item:
        print("REGISTRY:", json.dumps(item, ensure_ascii=False))
print("ROLLING_STD_SOURCE_HITS:", len(result["imports"]))
for item in result["imports"]:
    print("SOURCE:", json.dumps(item, ensure_ascii=False))
print("AST_OR_SCAN_ERRORS:", len(result["errors"]))
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:", json_path)
print("TEXT_REPORT:", text_path)
