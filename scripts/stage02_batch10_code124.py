from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"

files = sorted(
    REPORTS.glob("STAGE02_BATCH10_CODE123_*.json"),
    key=lambda p: p.stat().st_mtime,
    reverse=True
)

if not files:
    raise SystemExit("CODE123_REPORT_NOT_FOUND")

data = json.loads(files[0].read_text(encoding="utf-8"))

print("CODE124 — TARGETED DEFECT EXTRACTION")
print("SOURCE:", files[0].name)

terms = (
    "import", "failure", "failed", "error", "iran",
    "indicator", "missing", "unmapped", "exception",
    "traceback", "module", "callable"
)

def walk(obj, path="root"):
    if isinstance(obj, dict):
        for key, value in obj.items():
            current = f"{path}.{key}"
            if any(term in str(key).lower() for term in terms):
                print(f"\n[{current}]")
                print(json.dumps(value, ensure_ascii=False, indent=2)[:12000])
            elif isinstance(value, (dict, list)):
                walk(value, current)
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            walk(value, f"{path}[{index}]")

walk(data)

print("\nCODE124: COMPLETE")
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
