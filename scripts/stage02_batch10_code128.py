from pathlib import Path
import ast, json, time

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "src/quant_ai_sentiment/ml_api.py"
REPORTS = ROOT / "reports"

source = TARGET.read_text(encoding="utf-8")
tree = ast.parse(source)

result = {
    "code": 128,
    "file": str(TARGET.relative_to(ROOT)),
    "imports": [],
    "annotations": [],
    "class_names": [],
    "function_names": [],
    "forward_references": [],
    "errors": []
}

for node in tree.body:
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        result["imports"].append(ast.get_source_segment(source, node))
    elif isinstance(node, ast.ClassDef):
        result["class_names"].append({
            "name": node.name, "line": node.lineno
        })
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        result["function_names"].append({
            "name": node.name, "line": node.lineno
        })

for node in ast.walk(tree):
    if isinstance(node, ast.AnnAssign):
        result["annotations"].append({
            "line": node.lineno,
            "annotation": ast.dump(node.annotation),
            "source": ast.get_source_segment(source, node)
        })
    elif isinstance(node, ast.arg) and node.annotation:
        result["annotations"].append({
            "line": node.lineno,
            "argument": node.arg,
            "annotation": ast.dump(node.annotation)
        })
    elif isinstance(node, ast.Name) and node.id == "ClassificationRequest":
        result["forward_references"].append({
            "line": node.lineno,
            "context": type(node.ctx).__name__
        })
    elif isinstance(node, ast.Constant) and isinstance(node.value, str):
        if "ClassificationRequest" in node.value:
            result["forward_references"].append({
                "line": node.lineno, "string": node.value
            })

print("IMPORTS:")
for item in result["imports"]:
    print(item)

print("\nCLASSES:", result["class_names"])
print("FUNCTIONS:", result["function_names"])
print("ANNOTATIONS:")
for item in result["annotations"]:
    print(item)
print("CLASSIFICATION_REFERENCES:", result["forward_references"])

stamp = time.strftime("%Y%m%dT%H%M%S")
REPORTS.mkdir(exist_ok=True)
path = REPORTS / f"STAGE02_BATCH10_CODE128_{stamp}.json"
path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

print("\nCODE128: COMPLETE")
print("ERRORS: 0")
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:", path)
