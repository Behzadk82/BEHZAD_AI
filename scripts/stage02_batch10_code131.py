from pathlib import Path
import sys
import json
import traceback
import importlib.metadata as md
import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

packages = [
    "fastapi", "starlette", "pydantic", "typing-extensions",
    "annotated-types", "anyio", "httpx"
]

result = {
    "code": "CODE131",
    "python": sys.version,
    "packages": {},
    "requirements": {},
    "fastapi_import_traceback": None,
    "fastapi_submodule_tracebacks": {},
    "database_modified": False,
    "migration_added": False
}

for package in packages:
    try:
        result["packages"][package] = md.version(package)
    except Exception as exc:
        result["packages"][package] = "NOT_INSTALLED: " + repr(exc)

for name in ["requirements.txt", "requirements-api.txt", "requirements-ml.txt", "pyproject.toml"]:
    path = ROOT / name
    if path.exists():
        result["requirements"][name] = path.read_text(
            encoding="utf-8", errors="replace"
        )[:12000]

try:
    import fastapi
    result["fastapi_import"] = "PASS"
    result["fastapi_file"] = getattr(fastapi, "__file__", None)
except Exception:
    result["fastapi_import"] = "FAIL"
    result["fastapi_import_traceback"] = traceback.format_exc()

for module in ["fastapi", "starlette", "pydantic"]:
    try:
        __import__(module)
        result["fastapi_submodule_tracebacks"][module] = "PASS"
    except Exception:
        result["fastapi_submodule_tracebacks"][module] = traceback.format_exc()

stamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
out = ROOT / "reports" / f"STAGE02_BATCH10_CODE131_{stamp}.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

print("CODE131: DEPENDENCY_COMPATIBILITY_DIAGNOSTIC")
print("PYTHON:", result["python"])
print("PACKAGES:", result["packages"])
print("REQUIREMENTS:")
for name, content in result["requirements"].items():
    print(f"\n--- {name} ---\n{content}")
print("\nFASTAPI_IMPORT:", result.get("fastapi_import"))
print("FASTAPI_TRACEBACK:")
print(result.get("fastapi_import_traceback"))
print("\nSUBMODULE_CHECKS:")
for name, status in result["fastapi_submodule_tracebacks"].items():
    print(f"\n{name}: {status}")
print("\nDATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:", out)
print("CODE131: COMPLETE")
