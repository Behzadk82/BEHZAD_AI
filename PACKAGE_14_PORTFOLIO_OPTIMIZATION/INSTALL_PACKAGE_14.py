#!/usr/bin/env python3
"""Termux installer for BEHZAD_AI stage 14."""
from pathlib import Path
import importlib, json, shutil, sqlite3, sys

PACKAGE_DIR = Path(__file__).resolve().parent
STAGE = "14"

def find_project_root():
    candidates = [Path.cwd().resolve(), PACKAGE_DIR.parent.resolve()]
    for start in list(candidates): candidates.extend(start.parents)
    seen=set()
    for candidate in candidates:
        if candidate in seen: continue
        seen.add(candidate)
        if (candidate/'src'/'core'/'database.py').is_file() and (candidate/'database').is_dir(): return candidate
    raise SystemExit("PROJECT_ROOT_NOT_FOUND: از ریشه BEHZAD_AI اجرا کنید؛ src/core/database.py و database/ لازم است. cwd="+str(Path.cwd()))

PROJECT=find_project_root()
for entry in (str(PROJECT), str(PROJECT/'src')):
    if entry not in sys.path: sys.path.insert(0,entry)
control=PROJECT/'PROJECT_CONTROL'; backup=control/'backups'/f'pre_stage{STAGE}_package_install'
backup.mkdir(parents=True,exist_ok=True)
db=PROJECT/'database'/'behzad_ai.sqlite3'; backup_file=None
if db.exists():
    backup_file=backup/f'behzad_ai_pre_stage{STAGE}.sqlite3'
    src=sqlite3.connect(str(db)); dst=sqlite3.connect(str(backup_file))
    try: src.backup(dst)
    finally: dst.close(); src.close()
payload=PACKAGE_DIR/'payload'
if not payload.is_dir(): raise SystemExit('PACKAGE_PAYLOAD_MISSING: '+str(payload))
for source in sorted(payload.rglob('*')):
    if not source.is_file() or '__pycache__' in source.parts or source.suffix=='.pyc': continue
    rel=source.relative_to(payload); dest=PROJECT/rel; dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists() and rel.parts[0]=='src': shutil.copy2(dest,backup/(str(rel).replace('/','__')+'.bak'))
    shutil.copy2(source,dest)
try: module=importlib.import_module('src.core.database')
except Exception as exc:
    raise SystemExit('CORE_DATABASE_IMPORT_FAILED: '+repr(exc)+' | project='+str(PROJECT)+' | src='+str((PROJECT/'src').is_dir())+' | sys_path='+repr(sys.path[:5]))
Database=getattr(module,'Database',None)
if Database is None: raise SystemExit('CORE_DATABASE_CONTRACT_FAILED: Database class missing')
database=Database(db); applied=database.initialize(PROJECT/'database'/'schema'); health=database.health_check()
if not isinstance(health,dict) or not health.get('ok'): raise SystemExit('DATABASE_HEALTH_FAILED: '+json.dumps(health,ensure_ascii=False,default=str))
report={'package':STAGE,'project_root':str(PROJECT),'backup_directory':str(backup),'database_backup':str(backup_file) if backup_file else None,'migrations_applied':applied,'database_health':health,'source_acceptance':'AWAITING_SOURCE','infrastructure_acceptance':'AWAITING_INFRASTRUCTURE','stage_status':'IN_PROGRESS'}
path=control/f'STAGE{STAGE}_INSTALL_REPORT.json'; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2,default=str))
