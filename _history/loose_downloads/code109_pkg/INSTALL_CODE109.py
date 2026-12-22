#!/usr/bin/env python3
from pathlib import Path
import shutil
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent/"BEHZAD_AI"
if not PROJECT.is_dir(): raise SystemExit(f"Project not found: {PROJECT}")
target=PROJECT/"scripts"/"stage02_targeted_inventory_code109.py"
if target.exists(): raise SystemExit(f"Refusing overwrite: {target}")
target.parent.mkdir(parents=True,exist_ok=True)
shutil.copy2(HERE/"stage02_targeted_inventory_code109.py",target)
print("CODE 109 INSTALL: PASS")
print(f"INSTALLED: {target}")
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("NEXT: python scripts/stage02_targeted_inventory_code109.py")
