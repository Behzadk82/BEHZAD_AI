import sys
import ast
import json
import math
import inspect
import importlib
import statistics
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)

result = {
    "code": 120,
    "audit": "STAGE02_BATCH10_REGISTRY_AND_NUMERICAL_AUDIT",
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "database_modified": False,
    "migration_added": False,
    "checks": [],
    "errors": []
}

def check(name, status, details=None):
    result["checks"].append({
        "name": name,
        "status": status,
        "details": details
    })

def normalize(value):
    if hasattr(value, "tolist"):
        return value.tolist()
    if isinstance(value, tuple):
        return list(value)
    return value

# Check 1: project root and package
check(
    "PROJECT_ROOT",
    "PASS" if (ROOT / "src").is_dir() else "FAIL",
    str(ROOT)
)

# Check 2: import advanced module
try:
    advanced = importlib.import_module("src.indicators.advanced")
    check("ADVANCED_MODULE_IMPORT", "PASS", advanced.__file__)
except Exception as exc:
    advanced = None
    result["errors"].append({"check": "ADVANCED_MODULE_IMPORT", "error": repr(exc)})
    check("ADVANCED_MODULE_IMPORT", "FAIL", repr(exc))

# Check 3: rolling_std callable
fn = getattr(advanced, "rolling_std", None) if advanced else None
check(
    "ROLLING_STD_CALLABLE",
    "PASS" if callable(fn) else "FAIL",
    str(inspect.signature(fn)) if callable(fn) else None
)

# Check 4: numerical behavior
if callable(fn):
    cases = [
        ("constant", [5, 5, 5, 5], 3),
        ("ascending", [1, 2, 3, 4, 5], 3),
        ("negative", [-5, -3, -1, 1, 3], 3),
        ("decimal", [1.5, 2.5, 3.5, 4.5], 2),
        ("period_one", [1, 2, 3], 1),
        ("short_input", [1, 2], 3),
    ]

    for name, values, period in cases:
        try:
            actual = normalize(fn(values, period))
            check(
                "NUMERIC_" + name.upper(),
                "EXECUTED",
                {
                    "input": values,
                    "period": period,
                    "actual": actual
                }
            )
        except Exception as exc:
            check("NUMERIC_" + name.upper(), "ERROR", repr(exc))

# Check 5: source definition
if callable(fn):
    try:
        check(
            "ROLLING_STD_SOURCE",
            "PASS",
            {
                "file": inspect.getfile(fn),
                "line": inspect.getsourcelines(fn)[1],
                "source": inspect.getsource(fn)
            }
        )
    except Exception as exc:
        check("ROLLING_STD_SOURCE", "ERROR", repr(exc))

# Check 6: locate registry definitions across src
registry_hits = []
for path in (ROOT / "src").rglob("*.py"):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Name) and any(
                        token in target.id.upper()
                        for token in ("FUNCTIONS", "REGISTRY", "EXECUTION")
                    ):
                        registry_hits.append({
                            "file": str(path.relative_to(ROOT)),
                            "line": node.lineno,
                            "name": target.id
                        })
    except Exception as exc:
        result["errors"].append({
            "file": str(path.relative_to(ROOT)),
            "error": repr(exc)
        })

check("REGISTRY_DEFINITION_SCAN", "PASS", registry_hits)

# Check 7: locate ROLLING_STD references
references = []
for path in (ROOT / "src").rglob("*.py"):
    try:
        for number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), 1
        ):
            if "ROLLING_STD" in line.upper() or "rolling_std" in line:
                references.append({
                    "file": str(path.relative_to(ROOT)),
                    "line": number,
                    "text": line.strip()[:250]
                })
    except Exception as exc:
        result["errors"].append({"file": str(path), "error": repr(exc)})

check("ROLLING_STD_REFERENCE_SCAN", "PASS", references)

# Check 8: inspect known module exports
exports = {}
for module_name in (
    "src.indicators.advanced",
    "src.indicators.mother_execution",
    "src.indicators",
):
    try:
        module = importlib.import_module(module_name)
        exports[module_name] = {
            "file": getattr(module, "__file__", None),
            "rolling_std": callable(getattr(module, "rolling_std", None)),
            "_rolling_std": callable(getattr(module, "_rolling_std", None)),
            "standard_deviation": callable(getattr(module, "standard_deviation", None)),
        }
    except Exception as exc:
        exports[module_name] = {"error": repr(exc)}

check("MODULE_EXPORT_INSPECTION", "PASS", exports)

# Check 9: discover existing test references
test_hits = []
tests_dir = ROOT / "tests"
if tests_dir.exists():
    for path in tests_dir.rglob("*.py"):
        try:
            for number, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), 1
            ):
                if "rolling_std" in line.lower() or "standard_deviation" in line.lower():
                    test_hits.append({
                        "file": str(path.relative_to(ROOT)),
                        "line": number,
                        "text": line.strip()[:200]
                    })
        except Exception as exc:
            result["errors"].append({"file": str(path), "error": repr(exc)})

check("TEST_REFERENCE_SCAN", "PASS", test_hits)

# Check 10: compare actual outputs with population/sample standard deviation
if callable(fn):
    values = [1, 2, 3, 4, 5]
    period = 3
    try:
        actual = normalize(fn(values, period))
        expected_population = [
            statistics.pstdev(values[i-period+1:i+1])
            for i in range(period-1, len(values))
        ]
        expected_sample = [
            statistics.stdev(values[i-period+1:i+1])
            for i in range(period-1, len(values))
        ]

        actual_list = actual if isinstance(actual, list) else [actual]
        numeric = [
            float(x) for x in actual_list
            if isinstance(x, (int, float))
        ]

        pop_match = (
            len(numeric) == len(expected_population)
            and all(math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-10)
                    for a, b in zip(numeric, expected_population))
        )
        sample_match = (
            len(numeric) == len(expected_sample)
            and all(math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-10)
                    for a, b in zip(numeric, expected_sample))
        )

        check(
            "STANDARD_DEVIATION_CONVENTION",
            "PASS" if pop_match or sample_match else "REVIEW",
            {
                "actual": actual,
                "population_expected": expected_population,
                "sample_expected": expected_sample,
                "matches_population": pop_match,
                "matches_sample": sample_match
            }
        )
    except Exception as exc:
        check("STANDARD_DEVIATION_CONVENTION", "ERROR", repr(exc))

stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
json_path = REPORTS / f"STAGE02_BATCH10_CODE120_{stamp}.json"
text_path = REPORTS / f"STAGE02_BATCH10_CODE120_{stamp}.txt"

payload = json.dumps(result, ensure_ascii=False, indent=2, default=str)
json_path.write_text(payload, encoding="utf-8")
text_path.write_text(payload, encoding="utf-8")

print("CODE120: COMPLETE")
for item in result["checks"]:
    print(item["name"] + ":", item["status"])
print("CHECKS:", len(result["checks"]))
print("ERRORS:", len(result["errors"]))
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:", json_path)
print("TEXT_REPORT:", text_path)
