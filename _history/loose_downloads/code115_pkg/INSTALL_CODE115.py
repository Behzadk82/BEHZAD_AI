#!/usr/bin/env python3
from pathlib import Path
import shutil, sys
ROOT=Path.cwd().resolve()
SRC=Path(__file__).resolve().parent/"stage02_registry_forensics_code114.py"
DST=ROOT/"scripts"/SRC.name
if ROOT.name != "BEHZAD_AI" or not (ROOT/"src").is_dir() or not (ROOT/"database").is_dir():
    print("ERROR: current directory must be the BEHZAD_AI project root")
    print("CURRENT_DIRECTORY:",ROOT)
    print("EXPECTED: ~/storage/downloads/BEHZAD_AI")
    sys.exit(2)
if not SRC.is_file():
    print("ERROR: CODE114 audit script missing:",SRC); sys.exit(2)
if DST.exists():
    print("ERROR: target exists; refusing overwrite:",DST)
    print("Use the existing script or move it aside manually; no file was changed.")
    sys.exit(3)
DST.parent.mkdir(parents=True,exist_ok=True)
shutil.copy2(SRC,DST)
print("CODE 115 INSTALL: PASS")
print("INSTALLED:",DST)
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("NEXT: python scripts/stage02_registry_forensics_code114.py")
