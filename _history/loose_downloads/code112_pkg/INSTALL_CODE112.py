#!/usr/bin/env python3
from pathlib import Path
import shutil
import sys

ROOT = Path.cwd()
if not (ROOT / "src").is_dir() or not (ROOT / "database").is_dir():
    print("ERROR: run installer from BEHZAD_AI project root")
    raise SystemExit(2)

source = Path(__file__).resolve().parent / "stage02_rolling_std_source_audit_code112.py"
target = ROOT / "scripts" / source.name
target.parent.mkdir(parents=True, exist_ok=True)
if target.exists():
    print(f"ERROR: refusing to overwrite existing file: {target}")
    raise SystemExit(3)
shutil.copy2(source, target)
print("CODE 112 INSTALL: PASS")
print(f"INSTALLED: {target}")
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print(f"NEXT: python scripts/{target.name}")
