#!/usr/bin/env python3
"""Read-only source and test-evidence inspection for Standard Deviation."""
from pathlib import Path
import ast
import inspect
import json
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def emit(k, v):
    print(f"{k}: {v}")

def main():
    report = {
        "audit": "STAGE02_ROLLING_STD_SOURCE_AUDIT_CODE112",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project": str(ROOT),
        "database_modified": False,
        "migration_added": False,
    }
    try:
        from src.indicators.advanced import ROLLING_STD
        sig = str(inspect.signature(ROLLING_STD))
        src_file = Path(inspect.getsourcefile(ROLLING_STD)).resolve()
        source_lines, first_line = inspect.getsourcelines(ROLLING_STD)
        source_text = "".join(source_lines)
        report.update({
            "callable": callable(ROLLING_STD),
            "signature": sig,
            "source_file": str(src_file.relative_to(ROOT)),
            "source_line": first_line,
            "source": source_text,
        })
        try:
            ast.parse(source_text)
            report["source_ast_parse"] = "PASS"
        except SyntaxError as exc:
            report["source_ast_parse"] = f"FAIL: {exc}"
    except Exception as exc:
        report["callable"] = False
        report["import_error"] = f"{type(exc).__name__}: {exc}"

    # Find direct references in test sources; this is evidence discovery only.
    hits = []
    parse_errors = []
    tests_dir = ROOT / "tests"
    if tests_dir.exists():
        for path in sorted(tests_dir.rglob("*.py")):
            try:
                content = path.read_text(encoding="utf-8")
                tree = ast.parse(content)
                if "ROLLING_STD" in content or "rolling_std" in content.lower():
                    hits.append({
                        "file": str(path.relative_to(ROOT)),
                        "mentions": content.count("ROLLING_STD") + content.lower().count("rolling_std"),
                    })
            except Exception as exc:
                parse_errors.append({
                    "file": str(path.relative_to(ROOT)),
                    "error": f"{type(exc).__name__}: {exc}",
                })
    report["test_files_mentioning_rolling_std"] = hits
    report["test_ast_parse_errors"] = parse_errors
    report["test_evidence_is_lexical_only"] = True

    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    json_path = reports / f"STAGE02_ROLLING_STD_SOURCE_AUDIT_CODE112_{stamp}.json"
    txt_path = reports / f"STAGE02_ROLLING_STD_SOURCE_AUDIT_CODE112_{stamp}.txt"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "STAGE02_ROLLING_STD_SOURCE_AUDIT_CODE112: COMPLETE",
        f"CALLABLE: {report.get('callable')}",
        f"SIGNATURE: {report.get('signature', 'N/A')}",
        f"SOURCE_FILE: {report.get('source_file', 'N/A')}",
        f"SOURCE_LINE: {report.get('source_line', 'N/A')}",
        f"SOURCE_AST_PARSE: {report.get('source_ast_parse', 'N/A')}",
        f"TEST_FILES_MENTIONING_ROLLING_STD: {len(hits)}",
        f"TEST_AST_PARSE_ERRORS: {len(parse_errors)}",
        "TEST_EVIDENCE: LEXICAL_ONLY",
        "DATABASE_MODIFIED: NO",
        "MIGRATION_ADDED: NO",
        f"JSON_REPORT: {json_path}",
        f"TEXT_REPORT: {txt_path}",
        "",
        "----- ROLLING_STD SOURCE -----",
        report.get("source", report.get("import_error", "SOURCE UNAVAILABLE")),
        "----- TEST REFERENCES -----",
    ]
    for item in hits:
        lines.append(f"{item['file']} | mentions={item['mentions']}")
    txt_path.write_text("\n".join(lines), encoding="utf-8")
    for line in lines:
        print(line)

if __name__ == "__main__":
    main()
