#!/usr/bin/env python3
from pathlib import Path
import shutil
H=Path(__file__).resolve().parent
P=H.parent/"BEHZAD_AI"
if not P.is_dir(): raise SystemExit(f"Project not found: {P}")
t=P/"scripts"/"stage02_mother_callable_reconciliation_code110.py"
if t.exists(): raise SystemExit(f"Refusing overwrite: {t}")
t.parent.mkdir(parents=True,exist_ok=True)
shutil.copy2(H/"stage02_mother_callable_reconciliation_code110.py",t)
print("CODE 110 INSTALL: PASS")
print(f"INSTALLED: {t}")
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("NEXT: python scripts/stage02_mother_callable_reconciliation_code110.py")
