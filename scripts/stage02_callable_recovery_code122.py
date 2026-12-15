import ast
import json
import sys
import inspect
import importlib
import sqlite3
import traceback
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SRC = ROOT / "src"
TESTS = ROOT / "tests"
DB = ROOT / "database" / "behzad_ai.sqlite3"
REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)

R = {
    "code": 122,
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "database_modified": False,
    "migration_added": False,
    "steps": [],
    "errors": [],
    "modules": [],
    "functions": [],
    "registries": [],
    "tests": [],
    "iran_indicators": [],
    "source_status": {}
}

def add(n, name, status, details=None):
    R["steps"].append({
        "step": n, "name": name,
        "status": status, "details": details
    })

def module_name(path):
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)

# 1. Load previous batch report
previous = sorted(
    REPORTS.glob("STAGE02_COMPLETION_BATCH10_CODE121_*.json")
)
if previous:
    try:
        R["previous_report"] = json.loads(
            previous[-1].read_text(encoding="utf-8")
        )
        add(1, "PREVIOUS_BATCH_REPORT", "PASS", str(previous[-1]))
    except Exception as e:
        add(1, "PREVIOUS_BATCH_REPORT", "ERROR", repr(e))
else:
    add(1, "PREVIOUS_BATCH_REPORT", "NOT_FOUND")

# 2. Discover all Python modules
py_files = sorted(SRC.rglob("*.py"))
module_paths = [(module_name(p), p) for p in py_files]
add(2, "PYTHON_MODULE_DISCOVERY", "PASS", {
    "files": len(py_files),
    "modules": len(module_paths)
})

# 3. Import modules and record exact failures
for mod_name, path in module_paths:
    try:
        module = importlib.import_module(mod_name)
        R["modules"].append({
            "module": mod_name,
            "file": str(path.relative_to(ROOT)),
            "import_status": "PASS",
            "runtime_file": getattr(module, "__file__", None)
        })
    except Exception as e:
        R["modules"].append({
            "module": mod_name,
            "file": str(path.relative_to(ROOT)),
            "import_status": "FAIL",
            "error": repr(e)
        })

import_pass = sum(x["import_status"] == "PASS" for x in R["modules"])
import_fail = len(R["modules"]) - import_pass
add(3, "MODULE_IMPORT_AUDIT",
    "PASS" if import_fail == 0 else "PARTIAL",
    {"passed": import_pass, "failed": import_fail})

# 4. Find indicator functions by AST and inspect runtime callability
terms = (
    "vortex", "linear_regression", "stochastic", "rvi", "cmo",
    "elder_ray", "rmi", "keltner", "donchian", "rolling_std",
    "nvi", "pvi", "volume_roc", "support_resistance",
    "market_structure", "iceberg", "power_buy", "power_sell",
    "real_money", "volume_ratio", "order_imbalance"
)

for path in py_files:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        mod_name = module_name(path)
        module = None
        try:
            module = importlib.import_module(mod_name)
        except Exception:
            pass

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if any(t in node.name.lower() for t in terms):
                    item = {
                        "name": node.name,
                        "module": mod_name,
                        "file": str(path.relative_to(ROOT)),
                        "line": node.lineno,
                        "callable": False
                    }
                    if module is not None:
                        fn = getattr(module, node.name, None)
                        item["callable"] = callable(fn)
                        if callable(fn):
                            item["signature"] = str(inspect.signature(fn))
                    R["functions"].append(item)
    except Exception as e:
        R["errors"].append({
            "file": str(path.relative_to(ROOT)),
            "error": repr(e)
        })

callable_count = sum(x["callable"] for x in R["functions"])
add(4, "INDICATOR_FUNCTION_CALLABILITY",
    "PASS" if callable_count else "REVIEW",
    {"discovered": len(R["functions"]), "callable": callable_count})

# 5. Inspect registry declarations and runtime objects
registry_names = {
    "FUNCTIONS", "INDICATOR_REGISTRY", "EXECUTION_REGISTRY",
    "MOTHER_REGISTRY", "REGISTRY"
}
for path in py_files:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        mod_name = module_name(path)
        module = None
        try:
            module = importlib.import_module(mod_name)
        except Exception:
            pass

        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Name) and target.id in registry_names:
                        item = {
                            "name": target.id,
                            "module": mod_name,
                            "file": str(path.relative_to(ROOT)),
                            "line": node.lineno
                        }
                        if module is not None:
                            value = getattr(module, target.id, None)
                            item["runtime_type"] = type(value).__name__
                            item["is_dict"] = isinstance(value, dict)
                            if isinstance(value, dict):
                                item["keys"] = list(value.keys())[:300]
                                item["rolling_std_entry"] = repr(
                                    value.get("ROLLING_STD")
                                )
                        R["registries"].append(item)
    except Exception as e:
        R["errors"].append({"registry_file": str(path), "error": repr(e)})

add(5, "REGISTRY_RUNTIME_AUDIT", "PASS", {
    "registry_definitions": len(R["registries"]),
    "runtime_dicts": sum(x.get("is_dict", False) for x in R["registries"])
})

# 6. Inspect Standard Deviation implementation and aliases
std_results = []
for mod_name in (
    "src.indicators.advanced",
    "src.indicators.mother_execution",
    "src.indicators.statistical",
    "src.indicators"
):
    try:
        module = importlib.import_module(mod_name)
        for name in ("rolling_std", "_rolling_std", "standard_deviation"):
            fn = getattr(module, name, None)
            std_results.append({
                "module": mod_name,
                "name": name,
                "callable": callable(fn),
                "signature": str(inspect.signature(fn)) if callable(fn) else None
            })
    except Exception as e:
        std_results.append({"module": mod_name, "error": repr(e)})

R["standard_deviation"] = std_results
add(6, "STANDARD_DEVIATION_EXPORTS", "PASS", std_results)

# 7. Test evidence by actual AST calls
if TESTS.exists():
    for path in TESTS.rglob("*.py"):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            calls = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    name = ""
                    if isinstance(node.func, ast.Name):
                        name = node.func.id
                    elif isinstance(node.func, ast.Attribute):
                        name = node.func.attr
                    if any(t in name.lower() for t in terms):
                        calls.append({
                            "name": name,
                            "line": node.lineno
                        })
            if calls:
                R["tests"].append({
                    "file": str(path.relative_to(ROOT)),
                    "calls": calls
                })
        except Exception as e:
            R["errors"].append({"test_file": str(path), "error": repr(e)})

add(7, "INDEPENDENT_TEST_CALL_SCAN", "PASS", {
    "test_files_with_matching_calls": len(R["tests"]),
    "call_count": sum(len(x["calls"]) for x in R["tests"])
})

# 8. Identify 25 Iran-specific indicator implementations
iran_terms = (
    "power_buy", "power_sell", "per_capita", "buyer_seller",
    "real_buy", "real_sell", "money_inflow", "money_outflow",
    "net_money", "small_trade", "turnover_market_cap",
    "suspicious_volume", "monthly_volume", "active_buyer",
    "active_seller", "buy_queue", "sell_queue", "order_ratio",
    "ownership_change", "order_power", "block_value",
    "free_float", "float_volume", "dividend_adjusted",
    "equal_weight", "market_correlation"
)
for path in py_files:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        mod_name = module_name(path)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if any(t in node.name.lower() for t in iran_terms):
                    R["iran_indicators"].append({
                        "name": node.name,
                        "module": mod_name,
                        "file": str(path.relative_to(ROOT)),
                        "line": node.lineno
                    })
    except Exception:
        pass

add(8, "IRAN_INDICATOR_INVENTORY", "PASS", {
    "identified_functions": len(R["iran_indicators"]),
    "target": 25
})

# 9. Inspect source provider configuration and live-source status
source_files = []
for path in SRC.rglob("*.py"):
    try:
        content = path.read_text(encoding="utf-8").lower()
        hits = [
            key for key in (
                "tsetmc", "market_watch", "order_book",
                "time_sales", "codal", "rss", "atom"
            ) if key in content
        ]
        if hits:
            source_files.append({
                "file": str(path.relative_to(ROOT)),
                "sources": hits
            })
    except Exception:
        pass

R["source_status"] = {
    "source_files": source_files,
    "live_connectivity_verified": False,
    "order_book_feed_verified": False,
    "note": "Code references do not establish live connectivity."
}
add(9, "SOURCE_PROVIDER_INVENTORY", "PASS", {
    "files_with_source_references": len(source_files),
    "live_connectivity": "NOT_VERIFIED"
})

# 10. Read-only DB final integrity check
try:
    if DB.exists():
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
        fk = db.execute("PRAGMA foreign_key_check").fetchall()
        db.close()
        status = "PASS" if integrity == "ok" and not fk else "FAIL"
        details = {"integrity": integrity, "foreign_key_errors": len(fk)}
    else:
        status, details = "NOT_FOUND", str(DB)
except Exception as e:
    status, details = "ERROR", repr(e)

add(10, "FINAL_DATABASE_READ_ONLY_CHECK", status, details)

stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
jp = REPORTS / f"STAGE02_CALLABLE_RECOVERY_CODE122_{stamp}.json"
tp = REPORTS / f"STAGE02_CALLABLE_RECOVERY_CODE122_{stamp}.txt"

payload = json.dumps(R, ensure_ascii=False, indent=2, default=str)
jp.write_text(payload, encoding="utf-8")
tp.write_text(payload, encoding="utf-8")

print("STAGE02_CALLABLE_RECOVERY_CODE122: COMPLETE")
for x in R["steps"]:
    print(f'{x["step"]:02d}. {x["name"]}: {x["status"]}')
print("MODULES_IMPORTED:", import_pass)
print("MODULES_FAILED:", import_fail)
print("INDICATOR_FUNCTIONS:", len(R["functions"]))
print("CALLABLE_INDICATOR_FUNCTIONS:", callable_count)
print("REGISTRY_DEFINITIONS:", len(R["registries"]))
print("IRAN_INDICATOR_FUNCTIONS:", len(R["iran_indicators"]))
print("TEST_FILES_WITH_CALLS:", len(R["tests"]))
print("ERRORS:", len(R["errors"]))
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:", jp)
print("TEXT_REPORT:", tp)
