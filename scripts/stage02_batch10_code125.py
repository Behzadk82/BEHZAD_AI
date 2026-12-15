from pathlib import Path
import json

root = Path(__file__).resolve().parents[1]
reports = root / "reports"
files = sorted(
    reports.glob("STAGE02_BATCH10_CODE123_*.json"),
    key=lambda p: p.stat().st_mtime,
    reverse=True
)
if not files:
    raise SystemExit("CODE123_REPORT_NOT_FOUND")

data = json.loads(files[0].read_text(encoding="utf-8"))

print("SOURCE:", files[0].name)
print("TOP_LEVEL_KEYS:", list(data.keys()))

def inspect(obj, path="root"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}"
            if isinstance(v, (dict, list)):
                inspect(v, p)
            else:
                print(f"{p} = {v}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            inspect(v, f"{path}[{i}]")
    else:
        print(f"{path} = {obj}")

inspect(data)
print("CODE125: COMPLETE")
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
