from pathlib import Path
import json
import sys
import ast
import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

source = ROOT / "src/quant_ai_sentiment/ml_pipeline.py"
report_dir = ROOT / "reports"
report_dir.mkdir(exist_ok=True)

result = {
    "code": "CODE130",
    "file": str(source),
    "source_lines": {},
    "imports": [],
    "fastapi_versions": {},
    "database_modified": False,
    "migration_added": False,
    "errors": []
}

try:
    lines = source.read_text(encoding="utf-8").splitlines()
    for start, end in [(270, 330), (1, 25)]:
        result["source_lines"][f"{start}-{end}"] = [
            {"line": i, "text": lines[i-1]}
            for i in range(start, min(end, len(lines)) + 1)
        ]

    tree = ast.parse("\n".join(lines))
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            result["imports"].append(ast.get_source_segment("\n".join(lines), node))

    try:
        import fastapi
        result["fastapi_versions"]["fastapi"] = getattr(fastapi, "__version__", "unknown")
    except Exception as e:
        result["fastapi_versions"]["fastapi_error"] = repr(e)

    try:
        import pydantic
        result["fastapi_versions"]["pydantic"] = getattr(pydantic, "__version__", "unknown")
    except Exception as e:
        result["fastapi_versions"]["pydantic_error"] = repr(e)

except Exception as e:
    result["errors"].append(repr(e))

stamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
out = report_dir / f"STAGE02_BATCH10_CODE130_{stamp}.json"
out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

print("CODE130: FASTAPI_ANNOTATION_FORENSIC")
for section, items in result["source_lines"].items():
    print(f"\n--- SOURCE LINES {section} ---")
    for item in items:
        print(f'{item["line"]}: {item["text"]}')

print("\nIMPORTS:", result["imports"])
print("VERSIONS:", result["fastapi_versions"])
print("ERRORS:", result["errors"])
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:", out)
print("CODE130: COMPLETE")
