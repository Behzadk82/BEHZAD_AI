#!/usr/bin/env python3
"""Read-only inspection of ROLLING_STD registry wiring and module exports."""
from pathlib import Path
import importlib
import inspect
import json
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def main():
    report = {
        "audit": "STAGE02_ROLLING_STD_REGISTRY_WIRING_CODE113",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "database_modified": False,
        "migration_added": False,
    }
    print("STAGE02_ROLLING_STD_REGISTRY_WIRING_CODE113: START")
    for modname in ("src.indicators.advanced", "src.indicators.mother_execution"):
        try:
            mod = importlib.import_module(modname)
            matches = []
            for name, obj in vars(mod).items():
                if any(term in name.upper() for term in ("ROLLING", "STD", "DEVIATION")):
                    matches.append({
                        "name": name,
                        "callable": callable(obj),
                        "type": type(obj).__name__,
                        "signature": str(inspect.signature(obj)) if callable(obj) else None,
                        "module": getattr(obj, "__module__", None),
                        "source_file": inspect.getsourcefile(obj) if callable(obj) else None,
                    })
            report[modname] = {
                "module_file": getattr(mod, "__file__", None),
                "matching_exports": matches,
            }
            print(f"MODULE: {modname}")
            print(f"MODULE_FILE: {getattr(mod, '__file__', None)}")
            for item in matches:
                print("MODULE_MATCH: " + json.dumps(item, ensure_ascii=False))
        except Exception as exc:
            report[modname] = {"import_error": f"{type(exc).__name__}: {exc}"}
            print(f"MODULE_IMPORT_ERROR: {modname}: {type(exc).__name__}: {exc}")

    # Inspect the actual execution registry if exposed by mother_execution.
    registry = None
    mother = None
    try:
        mother = importlib.import_module("src.indicators.mother_execution")
        registry = getattr(mother, "FUNCTIONS", None)
    except Exception:
        pass

    if isinstance(registry, dict):
        matches = []
        for key, fn in registry.items():
            if "ROLLING_STD" in str(key).upper() or "ROLLING_STD" in getattr(fn, "__name__", "").upper():
                matches.append({
                    "key": str(key),
                    "callable": callable(fn),
                    "function_name": getattr(fn, "__name__", None),
                    "signature": str(inspect.signature(fn)) if callable(fn) else None,
                    "module": getattr(fn, "__module__", None),
                    "source_file": inspect.getsourcefile(fn) if callable(fn) else None,
                })
        report["registry_found"] = True
        report["registry_size"] = len(registry)
        report["registry_matches"] = matches
        print(f"FUNCTIONS_REGISTRY_FOUND: YES")
        print(f"FUNCTIONS_REGISTRY_SIZE: {len(registry)}")
        print(f"ROLLING_STD_REGISTRY_MATCHES: {len(matches)}")
        for item in matches:
            print("REGISTRY_MATCH: " + json.dumps(item, ensure_ascii=False))
    else:
        report["registry_found"] = False
        report["registry_type"] = type(registry).__name__
        print(f"FUNCTIONS_REGISTRY_FOUND: NO (type={type(registry).__name__})")

    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    jp = reports / f"STAGE02_ROLLING_STD_REGISTRY_WIRING_CODE113_{stamp}.json"
    tp = reports / f"STAGE02_ROLLING_STD_REGISTRY_WIRING_CODE113_{stamp}.txt"
    jp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "STAGE02_ROLLING_STD_REGISTRY_WIRING_CODE113: COMPLETE",
        f"FUNCTIONS_REGISTRY_FOUND: {report.get('registry_found')}",
        f"FUNCTIONS_REGISTRY_SIZE: {report.get('registry_size', 'N/A')}",
        f"ROLLING_STD_REGISTRY_MATCHES: {len(report.get('registry_matches', []))}",
        "DATABASE_MODIFIED: NO",
        "MIGRATION_ADDED: NO",
        f"JSON_REPORT: {jp}",
        f"TEXT_REPORT: {tp}",
    ]
    tp.write_text("\n".join(lines), encoding="utf-8")
    for line in lines:
        print(line)

if __name__ == "__main__":
    main()
