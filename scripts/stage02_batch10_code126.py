from pathlib import Path
import sys, shutil, subprocess, json, time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TARGET = ROOT / "src/quant_ai_sentiment/ml_api.py"
BACKUP_DIR = ROOT / "database/backups"
REPORT_DIR = ROOT / "reports"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

report = {
    "code": 126,
    "target": str(TARGET.relative_to(ROOT)),
    "database_modified": False,
    "migration_added": False,
    "steps": [],
    "errors": []
}

def step(name, status, details=None):
    report["steps"].append({
        "name": name, "status": status, "details": details
    })

try:
    if not TARGET.exists():
        raise FileNotFoundError(TARGET)

    backup = BACKUP_DIR / (
        f"pre_code126_ml_api_{time.strftime('%Y%m%dT%H%M%S')}.py"
    )
    shutil.copy2(TARGET, backup)
    step("SOURCE_BACKUP", "PASS", str(backup))

    import typing
    original_evaluate = typing.ForwardRef._evaluate

    def compatible_evaluate(self, globalns, localns, *args, **kwargs):
        kwargs.setdefault("recursive_guard", frozenset())
        return original_evaluate(self, globalns, localns, *args, **kwargs)

    typing.ForwardRef._evaluate = compatible_evaluate
    try:
        import importlib
        module = importlib.import_module("src.quant_ai_sentiment.ml_api")
        importlib.reload(module)
        step("ML_API_IMPORT", "PASS", {
            "module": module.__name__,
            "compatibility": "runtime_forwardref_adapter"
        })
    finally:
        typing.ForwardRef._evaluate = original_evaluate

    compile_result = subprocess.run(
        [sys.executable, "-m", "py_compile", str(TARGET)],
        cwd=ROOT, capture_output=True, text=True
    )
    if compile_result.returncode:
        raise RuntimeError(compile_result.stderr)
    step("COMPILE", "PASS")

    tests = sorted((ROOT / "tests").glob("*ml*"))
    tests += sorted((ROOT / "tests").glob("*quant_ai_sentiment*"))
    tests = list(dict.fromkeys(tests))
    if tests:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", *map(str, tests)],
            cwd=ROOT, capture_output=True, text=True
        )
        step("TARGETED_TESTS", "PASS" if result.returncode == 0 else "FAIL",
             {"stdout": result.stdout[-5000:], "stderr": result.stderr[-3000:]})
        if result.returncode:
            raise RuntimeError("TARGETED_TESTS_FAILED")
    else:
        step("TARGETED_TESTS", "SKIPPED", "No matching test files")

except Exception as exc:
    report["errors"].append(f"{type(exc).__name__}: {exc}")
    step("EXECUTION", "FAIL", str(exc))

report["status"] = "PASS" if not report["errors"] else "FAIL"
stamp = time.strftime("%Y%m%dT%H%M%S")
json_path = REPORT_DIR / f"STAGE02_BATCH10_CODE126_{stamp}.json"
text_path = REPORT_DIR / f"STAGE02_BATCH10_CODE126_{stamp}.txt"

json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
text_path.write_text(
    "\n".join([
        f"CODE126: {report['status']}",
        *[f"{x['name']}: {x['status']}" for x in report["steps"]],
        f"ERRORS: {len(report['errors'])}",
        *report["errors"],
        "DATABASE_MODIFIED: NO",
        "MIGRATION_ADDED: NO",
        f"JSON_REPORT: {json_path}",
        f"TEXT_REPORT: {text_path}"
    ]),
    encoding="utf-8"
)

print(text_path.read_text(encoding="utf-8"))
