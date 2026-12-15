from pathlib import Path
import ast, json, time

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src/quant_ai_sentiment"
REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)

result = {
    "code": 129,
    "target_symbol": "ClassificationRequest",
    "files": [],
    "references": [],
    "definitions": [],
    "imports": [],
    "errors": []
}

for path in sorted(PKG.rglob("*.py")):
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        item = {
            "file": str(path.relative_to(ROOT)),
            "classes": [],
            "functions": [],
            "imports": [],
            "references": []
        }

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                item["classes"].append(node.name)
                if node.name == "ClassificationRequest":
                    result["definitions"].append({
                        "file": item["file"], "line": node.lineno
                    })
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                item["functions"].append(node.name)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                text = ast.get_source_segment(source, node)
                item["imports"].append(text)
                if "ClassificationRequest" in (text or ""):
                    result["imports"].append({
                        "file": item["file"],
                        "line": node.lineno,
                        "source": text
                    })

        for node in ast.walk(tree):
            found = False
            if isinstance(node, ast.Name) and node.id == "ClassificationRequest":
                found = True
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                found = "ClassificationRequest" in node.value
            if found:
                ref = {
                    "file": item["file"],
                    "line": getattr(node, "lineno", None),
                    "node": type(node).__name__,
                    "source": ast.get_source_segment(source, node)
                }
                item["references"].append(ref)
                result["references"].append(ref)

        if item["classes"] or item["functions"] or item["references"]:
            result["files"].append(item)

    except Exception as exc:
        result["errors"].append({
            "file": str(path.relative_to(ROOT)),
            "error": repr(exc)
        })

for path in [
    PKG / "ml_pipeline.py",
    PKG / "ml_api.py"
]:
    if path.exists():
        lines = path.read_text(encoding="utf-8").splitlines()
        print(f"\n--- {path.relative_to(ROOT)} ({len(lines)} lines) ---")
        for i, line in enumerate(lines, 1):
            if (
                i <= 100
                or "ClassificationRequest" in line
                or "create_fastapi_app" in line
            ):
                print(f"{i}: {line}")

print("\nDEFINITIONS:", result["definitions"])
print("IMPORT_REFERENCES:", result["imports"])
print("SYMBOL_REFERENCES:", result["references"])
print("ERRORS:", result["errors"])

stamp = time.strftime("%Y%m%dT%H%M%S")
out = REPORTS / f"STAGE02_BATCH10_CODE129_{stamp}.json"
out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

print("\nCODE129: COMPLETE")
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:", out)
