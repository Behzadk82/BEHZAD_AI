#!/usr/bin/env python3
from pathlib import Path
import shutil
ROOT = Path.cwd()
if not (ROOT / "src").is_dir() or not (ROOT / "database").is_dir():
    print("ERROR: run from BEHZAD_AI project root")
    raise SystemExit(2)
src = Path(__file__).resolve().parent / "stage02_rolling_std_registry_wiring_code113.py"
dst = ROOT / "scripts" / src.name
dst.parent.mkdir(parents=True, exist_ok=True)
if dst.exists():
    print(f"ERROR: refusing to overwrite: {dst}")
    raise SystemExit(3)
shutil.copy2(src, dst)
print("CODE 113 INSTALL: PASS")
print(f"INSTALLED: {dst}")
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print(f"NEXT: python scripts/{dst.name}")
