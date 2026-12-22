#!/usr/bin/env python3
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent/"BEHZAD_AI"
if not PROJECT.is_dir(): raise SystemExit(f"Project not found: {PROJECT}")
target=PROJECT/"scripts"/"stage02_test_evidence_audit_code108.py"
if target.exists():
    backup=PROJECT/"database"/"backups"/"pre_code108_fix1"
    backup.mkdir(parents=True,exist_ok=True)
    import shutil, datetime
    stamp=datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
    shutil.copy2(target,backup/f"stage02_test_evidence_audit_code108_{stamp}.py")
target.parent.mkdir(parents=True,exist_ok=True)
source=HERE/"stage02_test_evidence_audit_code108.py"
target.write_bytes(source.read_bytes())
print("CODE 108 FIX1 INSTALL: PASS")
print(f"INSTALLED: {target}")
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("AUDIT: python scripts/stage02_test_evidence_audit_code108.py")
