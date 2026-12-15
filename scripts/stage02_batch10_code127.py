from pathlib import Path
import ast, json

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "src/quant_ai_sentiment/ml_api.py"
source = TARGET.read_text(encoding="utf-8")
lines = source.splitlines()

matches = [
    i for i, line in enumerate(lines)
    if "ClassificationRequest" in line
]

print("CODE127: ML_API_IMPORT_FAILURE_ANALYSIS")
print("FILE:", TARGET)
print("MATCH_COUNT:", len(matches))

for i in matches:
    start, end = max(0, i - 12), min(len(lines), i + 13)
    print(f"\n--- LINES {start+1}-{end} ---")
    for j in range(start, end):
        print(f"{j+1}: {lines[j]}")

try:
    tree = ast.parse(source)
    definitions = [
        (node.name, node.lineno)
        for node in tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    print("\nTOP_LEVEL_DEFINITIONS:")
    for name, line in definitions:
        if "Classification" in name or "Request" in name:
            print(name, line)
except Exception as exc:
    print("AST_ERROR:", repr(exc))

print("\nDATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("CODE127: COMPLETE")
