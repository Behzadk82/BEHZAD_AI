from pathlib import Path
import sys
import subprocess
import shutil
import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TARGET = ROOT / "src/quant_ai_sentiment"
BACKUP = ROOT / "database/backups"
BACKUP.mkdir(parents=True, exist_ok=True)

stamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
changed = []
failed = []

def run(cmd):
    return subprocess.run(
        cmd, cwd=ROOT, text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT
    )

print("CODE132: IMPLEMENTATION_BATCH")

# 1. Backup API source files
for rel in [
    "src/quant_ai_sentiment/ml_pipeline.py",
    "src/quant_ai_sentiment/ml_api.py",
]:
    src = ROOT / rel
    if src.exists():
        dst = BACKUP / f"code132_{stamp}_{src.name}"
        shutil.copy2(src, dst)
        changed.append(str(dst))

# 2. Install API dependencies from project specification
install = run([
    sys.executable, "-m", "pip", "install",
    "--upgrade", "-r", str(ROOT / "requirements-api.txt")
])
print("STEP01_API_DEPENDENCIES:", "PASS" if install.returncode == 0 else "FAIL")
if install.returncode:
    failed.append("API_DEPENDENCIES")
    print(install.stdout[-3000:])

# 3. Verify FastAPI import
if not failed:
    api = run([
        sys.executable, "-c",
        "import fastapi,pydantic; "
        "print('FASTAPI',fastapi.__version__); "
        "print('PYDANTIC',pydantic.__version__)"
    ])
    print("STEP02_FASTAPI_IMPORT:", "PASS" if api.returncode == 0 else "FAIL")
    if api.returncode:
        failed.append("FASTAPI_IMPORT")
        print(api.stdout[-3000:])

# 4. Verify project API factory
if not failed:
    factory = run([
        sys.executable, "-c",
        "from src.quant_ai_sentiment.ml_pipeline import create_fastapi_app; "
        "app=create_fastapi_app(); "
        "assert app is not None; "
        "print('API_FACTORY_PASS')"
    ])
    print("STEP03_API_FACTORY:", "PASS" if factory.returncode == 0 else "FAIL")
    if factory.returncode:
        failed.append("API_FACTORY")
        print(factory.stdout[-3000:])

# 5. Verify route registration
if not failed:
    routes = run([
        sys.executable, "-c",
        "from src.quant_ai_sentiment.ml_pipeline import create_fastapi_app; "
        "app=create_fastapi_app(); "
        "paths={r.path for r in app.routes}; "
        "required={'/health','/metrics/classification','/metrics/regression'}; "
        "assert required.issubset(paths), (required-paths); "
        "print('API_ROUTES_PASS', sorted(required))"
    ])
    print("STEP04_API_ROUTES:", "PASS" if routes.returncode == 0 else "FAIL")
    if routes.returncode:
        failed.append("API_ROUTES")
        print(routes.stdout[-3000:])

# 6. Verify classification metric endpoint logic
if not failed:
    metric = run([
        sys.executable, "-c",
        "from src.quant_ai_sentiment.ml_pipeline import evaluate_classification; "
        "r=evaluate_classification([1,0,1,0],[1,0,0,0]); "
        "assert isinstance(r,dict) and r; "
        "print('CLASSIFICATION_METRICS_PASS')"
    ])
    print("STEP05_CLASSIFICATION_METRICS:", "PASS" if metric.returncode == 0 else "FAIL")
    if metric.returncode:
        failed.append("CLASSIFICATION_METRICS")
        print(metric.stdout[-2000:])

# 7. Verify regression metric endpoint logic
if not failed:
    metric = run([
        sys.executable, "-c",
        "from src.quant_ai_sentiment.ml_pipeline import evaluate_regression; "
        "r=evaluate_regression([1.0,2.0,3.0],[1.1,1.9,3.2]); "
        "assert isinstance(r,dict) and r; "
        "print('REGRESSION_METRICS_PASS')"
    ])
    print("STEP06_REGRESSION_METRICS:", "PASS" if metric.returncode == 0 else "FAIL")
    if metric.returncode:
        failed.append("REGRESSION_METRICS")
        print(metric.stdout[-2000:])

# 8. Verify API wrapper import
if not failed:
    wrapper = run([
        sys.executable, "-c",
        "import src.quant_ai_sentiment.ml_api; "
        "assert src.quant_ai_sentiment.ml_api.app is not None; "
        "print('API_WRAPPER_PASS')"
    ])
    print("STEP07_API_WRAPPER:", "PASS" if wrapper.returncode == 0 else "FAIL")
    if wrapper.returncode:
        failed.append("API_WRAPPER")
        print(wrapper.stdout[-3000:])

# 9. Compile affected source files
compile_result = run([
    sys.executable, "-m", "compileall", "-q",
    str(TARGET / "ml_pipeline.py"),
    str(TARGET / "ml_api.py")
])
print("STEP08_COMPILE:", "PASS" if compile_result.returncode == 0 else "FAIL")
if compile_result.returncode:
    failed.append("COMPILE")
    print(compile_result.stdout[-2000:])

# 10. Targeted project tests
if not failed:
    tests = run([
        sys.executable, "-m", "pytest", "-q",
        "tests/test_quant_ai_sentiment.py"
    ])
    print("STEP09_TARGETED_TESTS:", "PASS" if tests.returncode == 0 else "FAIL")
    print(tests.stdout[-3000:])
    if tests.returncode:
        failed.append("TARGETED_TESTS")
else:
    print("STEP09_TARGETED_TESTS: BLOCKED")

print("STEP10_BACKUP:", "PASS" if changed else "NO_SOURCE_FILES_FOUND")
print("BACKUPS:", changed)
print("FAILED_STEPS:", failed)
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("CODE132:", "PASS" if not failed else "FAIL")
