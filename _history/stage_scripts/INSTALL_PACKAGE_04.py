#!/usr/bin/env python3
"""Safe additive installer for BEHZAD_AI Package 04."""
from __future__ import annotations
import hashlib, json, shutil, sqlite3, subprocess, sys, importlib.util
from datetime import datetime, timezone
from pathlib import Path

HERE=Path(__file__).resolve().parent
PAYLOAD=HERE/"PACKAGE_04_PAYLOAD"
CANDIDATES=[Path.cwd(),Path.home()/"storage"/"downloads"/"BEHZAD_AI",Path("/storage/emulated/0/Download/BEHZAD_AI")]
ROOT=next((p.resolve() for p in CANDIDATES if (p/"main.py").is_file() and (p/"src"/"core"/"database.py").is_file() and (p/"database").is_dir()),None)
if ROOT is None: raise SystemExit("ERROR: BEHZAD_AI project root not found; no changes made")
if not PAYLOAD.is_dir(): raise SystemExit("ERROR: package payload missing; extract the complete ZIP first")
manifest_path=HERE/"PACKAGE_04_MANIFEST.json"
if not manifest_path.is_file(): raise SystemExit("ERROR: release manifest missing")
manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
expected=manifest.get("payload_files",{})
if not expected: raise SystemExit("ERROR: empty release manifest")
FILES=[]
for rel_name, expected_hash in sorted(expected.items()):
    p=PAYLOAD/rel_name
    if not p.is_file(): raise SystemExit("ERROR: missing payload file: "+rel_name)
    actual=hashlib.sha256(p.read_bytes()).hexdigest()
    if actual!=expected_hash: raise SystemExit("ERROR: payload checksum mismatch: "+rel_name)
    FILES.append(p)
for p in FILES:
    rel=p.relative_to(PAYLOAD)
    if rel.is_absolute() or ".." in rel.parts: raise SystemExit("ERROR: unsafe payload path")

stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
backup=ROOT/"database"/"backups"/("pre_package04_"+stamp)
backup.mkdir(parents=True,exist_ok=False)
file_backup=backup/"files"; file_backup.mkdir()
db_path=ROOT/"database"/"behzad_ai.sqlite3"
if not db_path.is_file(): raise SystemExit("ERROR: central SQLite database missing; no changes made")
# Consistent SQLite backup before touching project files.
with sqlite3.connect(str(db_path)) as src, sqlite3.connect(str(backup/"behzad_ai.sqlite3")) as dst:
    src.backup(dst)
with sqlite3.connect(str(db_path)) as c:
    before_integrity=c.execute("PRAGMA integrity_check").fetchone()[0]
    before_migrations=c.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone() else 0
if before_integrity!="ok": raise SystemExit("ERROR: database integrity check failed before install")

changed=[]; installed=[]
try:
    for src in FILES:
        rel=src.relative_to(PAYLOAD); dst=ROOT/rel
        if not dst.resolve().is_relative_to(ROOT): raise RuntimeError("destination escapes project root")
        dst.parent.mkdir(parents=True,exist_ok=True)
        if dst.exists():
            b=file_backup/rel; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(dst,b)
            changed.append((dst,b))
        shutil.copy2(src,dst); installed.append(str(rel))
    # Full repository tests; pytest preferred, unittest fallback.
    if (ROOT/".venv").exists(): pass
    if importlib.util.find_spec("pytest"):
        cmd=[sys.executable,"-m","pytest","-q"]
    else:
        cmd=[sys.executable,"-m","unittest","discover","-s","tests","-t",".","-v"]
    run=subprocess.run(cmd,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if run.returncode:
        raise RuntimeError("TESTS_FAILED\n"+run.stdout[-12000:])
    with sqlite3.connect(str(db_path)) as c:
        after_integrity=c.execute("PRAGMA integrity_check").fetchone()[0]
        after_migrations=c.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone() else 0
    if after_integrity!="ok": raise RuntimeError("DATABASE_INTEGRITY_FAILED: "+str(after_integrity))
    if after_migrations!=before_migrations: raise RuntimeError("UNEXPECTED_MIGRATION_COUNT_CHANGE")
    report={"package":"PACKAGE_04_FUNDAMENTAL_ANALYSIS","status":"PASS","installed_at":datetime.now(timezone.utc).isoformat(),
      "project_root":str(ROOT),"database_backup":str(backup/"behzad_ai.sqlite3"),"files_installed":installed,
      "migrations_applied":[],"migration_count_before":before_migrations,"migration_count_after":after_migrations,
      "database_integrity":after_integrity,"tests":{"command":" ".join(cmd),"returncode":run.returncode,"output":run.stdout[-16000:]},
      "source_acceptance":"AWAITING_SOURCE","report":"PROJECT_CONTROL/PACKAGE_04_INSTALL_REPORT.json"}
    out=ROOT/"PROJECT_CONTROL"/"PACKAGE_04_INSTALL_REPORT.json"; out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("PACKAGE_04_INSTALL: PASS")
    print("TESTS:", next((x.strip() for x in run.stdout.splitlines() if "passed" in x or "OK" in x), "PASS"))
    print("MIGRATIONS_APPLIED: []")
    print("DATABASE_INTEGRITY:",after_integrity)
    print("DATABASE_BACKUP:",backup/"behzad_ai.sqlite3")
    print("REPORT:",out)
    print("STAGE_04_STATUS: IN_PROGRESS (real-source acceptance awaiting final data connection)")
except Exception as exc:
    for dst,b in reversed(changed):
        if b.exists(): shutil.copy2(b,dst)
    for item in installed:
        dst=ROOT/item
        if not any(x[0]==dst for x in changed): dst.unlink(missing_ok=True)
    print("PACKAGE_04_INSTALL: FAIL")
    print(str(exc))
    print("DATABASE_BACKUP:",backup/"behzad_ai.sqlite3")
    raise SystemExit(1)
