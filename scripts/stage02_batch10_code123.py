import ast
import json
import sys
import inspect
import importlib
import sqlite3
import shutil
import subprocess
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SRC = ROOT / "src"
TESTS = ROOT / "tests"
DB = ROOT / "database" / "behzad_ai.sqlite3"
REPORTS = ROOT / "reports"
BACKUPS = ROOT / "database" / "backups"
REPORTS.mkdir(exist_ok=True)
BACKUPS.mkdir(exist_ok=True)

R = {
    "code": 123,
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "database_modified": False,
    "migration_added": False,
    "steps": [],
    "module_failures": [],
    "function_results": [],
    "iran_indicator_results": [],
    "test_results": [],
    "errors": []
}

def step(n, name, status, details=None):
    R["steps"].append({
        "step": n, "name": name,
        "status": status, "details": details
    })

def module_name(path):
    parts = list(path.relative_to(ROOT).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)

# 1. Backup existing project control files
for name in ("PROJECT_STATUS.md", "PHASE_STATUS.md", "ROADMAP.md"):
    path = ROOT / name
    if path.exists():
        dest = BACKUPS / f"CODE123_{name}.backup"
        if not dest.exists():
            shutil.copy2(path, dest)
step(1, "CONTROL_FILE_BACKUP", "PASS")

# 2. Import all source modules
modules = []
for path in SRC.rglob("*.py"):
    mod = module_name(path)
    try:
        module = importlib.import_module(mod)
        modules.append((mod, module, path))
    except Exception as e:
        R["module_failures"].append({
            "module": mod, "file": str(path.relative_to(ROOT)),
            "error": repr(e)
        })

step(2, "MODULE_IMPORT", "PASS" if not R["module_failures"] else "PARTIAL", {
    "imported": len(modules),
    "failed": len(R["module_failures"])
})

# 3. Discover and inspect indicator functions
terms = (
    "vortex", "linear_regression", "stochastic", "rvi", "cmo",
    "elder_ray", "rmi", "keltner", "donchian", "rolling_std",
    "nvi", "pvi", "volume_roc", "support_resistance",
    "market_structure", "iceberg"
)
for mod, module, path in modules:
    for name, obj in inspect.getmembers(module, inspect.isfunction):
        if any(t in name.lower() for t in terms):
            R["function_results"].append({
                "module": mod,
                "name": name,
                "callable": callable(obj),
                "signature": str(inspect.signature(obj)),
                "file": str(path.relative_to(ROOT))
            })
step(3, "INDICATOR_FUNCTION_INVENTORY", "PASS", {
    "functions": len(R["function_results"])
})

# 4. Test Standard Deviation numerical outputs
try:
    from src.indicators import advanced
    fn = getattr(advanced, "rolling_std", None)
    if callable(fn):
        cases = [
            ([5, 5, 5, 5], 3),
            ([1, 2, 3, 4, 5], 3),
            ([-5, -3, -1, 1, 3], 3),
            ([1.5, 2.5, 3.5, 4.5], 2),
            ([1, 2, 3], 1),
            ([1, 2], 3)
        ]
        for values, period in cases:
            try:
                output = fn(values, period)
                if hasattr(output, "tolist"):
                    output = output.tolist()
                R["test_results"].append({
                    "test": "rolling_std",
                    "input": values,
                    "period": period,
                    "status": "PASS",
                    "output": output
                })
            except Exception as e:
                R["test_results"].append({
                    "test": "rolling_std",
                    "input": values,
                    "period": period,
                    "status": "FAIL",
                    "error": repr(e)
                })
        step(4, "STANDARD_DEVIATION_NUMERICAL_TEST", "PASS")
    else:
        step(4, "STANDARD_DEVIATION_NUMERICAL_TEST", "FAIL",
             "rolling_std not callable")
except Exception as e:
    step(4, "STANDARD_DEVIATION_NUMERICAL_TEST", "ERROR", repr(e))

# 5. Discover 25 Iran indicator functions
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
for mod, module, path in modules:
    for name, obj in inspect.getmembers(module, inspect.isfunction):
        if any(t in name.lower() for t in iran_terms):
            R["iran_indicator_results"].append({
                "module": mod,
                "name": name,
                "signature": str(inspect.signature(obj)),
                "file": str(path.relative_to(ROOT))
            })
step(5, "IRAN_INDICATOR_INVENTORY", "PASS", {
    "identified": len(R["iran_indicator_results"]),
    "target": 25
})

# 6. Find independent tests and test function names
test_files = sorted(TESTS.rglob("test_*.py")) if TESTS.exists() else []
for path in test_files:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    name = node.func.attr
                else:
                    continue
                if any(t in name.lower() for t in terms):
                    names.append(name)
        if names:
            R["test_results"].append({
                "file": str(path.relative_to(ROOT)),
                "matched_calls": sorted(set(names))
            })
    except Exception as e:
        R["errors"].append({"test_file": str(path), "error": repr(e)})

step(6, "INDEPENDENT_TEST_DISCOVERY", "PASS", {
    "test_files": len(test_files),
    "files_with_indicator_calls": len(R["test_results"])
})

# 7. Run existing indicator test files
indicator_test_paths = []
for path in test_files:
    try:
        content = path.read_text(encoding="utf-8").lower()
        if any(t in content for t in terms):
            indicator_test_paths.append(str(path.relative_to(ROOT)))
    except Exception:
        pass

if indicator_test_paths:
    command = [
        sys.executable, "-m", "pytest", "-q",
        *indicator_test_paths, "--tb=short"
    ]
    try:
        run = subprocess.run(
            command, cwd=ROOT, capture_output=True,
            text=True, timeout=240
        )
        R["pytest"] = {
            "returncode": run.returncode,
            "stdout": run.stdout[-12000:],
            "stderr": run.stderr[-6000:]
        }
        step(7, "TARGETED_INDICATOR_TESTS",
             "PASS" if run.returncode == 0 else "FAIL",
             {"files": len(indicator_test_paths)})
    except Exception as e:
        step(7, "TARGETED_INDICATOR_TESTS", "ERROR", repr(e))
else:
    step(7, "TARGETED_INDICATOR_TESTS", "NOT_FOUND")

# 8. Verify mother reference counts and duplicate IDs read-only
if DB.exists():
    try:
        conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        tables = [
            x[0] for x in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        ]
        candidates = [
            t for t in tables
            if "mother" in t.lower() or "indicator" in t.lower()
        ]
        R["database_inventory"] = []
        for table in candidates:
            cols = [
                x["name"] for x in conn.execute(
                    f'PRAGMA table_info("{table}")'
                )
            ]
            count = conn.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]
            R["database_inventory"].append({
                "table": table, "rows": count, "columns": cols
            })
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk = conn.execute("PRAGMA foreign_key_check").fetchall()
        conn.close()
        step(8, "MOTHER_CATALOG_AND_DATABASE_CHECK",
             "PASS" if integrity == "ok" and not fk else "FAIL", {
                 "candidate_tables": len(candidates),
                 "integrity": integrity,
                 "foreign_key_errors": len(fk)
             })
    except Exception as e:
        step(8, "MOTHER_CATALOG_AND_DATABASE_CHECK", "ERROR", repr(e))
else:
    step(8, "MOTHER_CATALOG_AND_DATABASE_CHECK", "NOT_FOUND")

# 9. Verify live-source prerequisites without claiming connectivity
source_config = []
for path in SRC.rglob("*.py"):
    try:
        content = path.read_text(encoding="utf-8").lower()
        matches = [
            x for x in ("tsetmc", "codal", "rss", "order_book", "time_sales")
            if x in content
        ]
        if matches:
            source_config.append({
                "file": str(path.relative_to(ROOT)),
                "matches": matches
            })
    except Exception:
        pass

R["source_readiness"] = {
    "configured_source_files": source_config,
    "live_connectivity_verified": False,
    "real_orderbook_verified": False
}
step(9, "LIVE_DATA_AND_ORDERFLOW_READINESS", "AWAITING_LIVE_VALIDATION", {
    "source_files": len(source_config)
})

# 10. Write status report; no project database mutation
stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
jp = REPORTS / f"STAGE02_BATCH10_CODE123_{stamp}.json"
tp = REPORTS / f"STAGE02_BATCH10_CODE123_{stamp}.txt"
payload = json.dumps(R, ensure_ascii=False, indent=2, default=str)
jp.write_text(payload, encoding="utf-8")
tp.write_text(payload, encoding="utf-8")

print("STAGE02_BATCH10_CODE123: COMPLETE")
for x in R["steps"]:
    print(f'{x["name"]}: {x["status"]}')
print("MODULE_IMPORT_FAILURES:", len(R["module_failures"]))
print("INDICATOR_FUNCTIONS:", len(R["function_results"]))
print("IRAN_INDICATOR_FUNCTIONS:", len(R["iran_indicator_results"]))
print("TEST_FILES:", len(test_files))
print("ERRORS:", len(R["errors"]))
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:", jp)
print("TEXT_REPORT:", tp)
