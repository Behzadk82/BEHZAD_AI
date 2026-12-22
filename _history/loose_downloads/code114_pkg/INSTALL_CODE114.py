#!/usr/bin/env python3
from pathlib import Path
import shutil, sys
ROOT=Path(__file__).resolve().parents[1]
SRC=Path(__file__).resolve().parent/"stage02_registry_forensics_code114.py"
DST=ROOT/"scripts"/SRC.name
if not (ROOT/"src").is_dir() or not (ROOT/"database").is_dir():
    print("ERROR: run installer from BEHZAD_AI project root"); sys.exit(2)
if DST.exists():
    print("ERROR: target exists; refusing overwrite:",DST); sys.exit(3)
DST.parent.mkdir(parents=True,exist_ok=True)
shutil.copy2(SRC,DST)
print("CODE 114 INSTALL: PASS")
print("INSTALLED:",DST)
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("NEXT: python scripts/stage02_registry_forensics_code114.py")
