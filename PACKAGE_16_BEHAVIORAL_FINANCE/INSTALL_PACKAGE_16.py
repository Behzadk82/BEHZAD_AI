from pathlib import Path
import os, sys, shutil, sqlite3, json, hashlib
from datetime import datetime, timezone

HERE=Path(__file__).resolve().parent

def find_root():
    candidates=[Path.cwd().resolve(), HERE.parent.resolve(), *HERE.parents]
    for c in candidates:
        if (c/'src'/'core'/'database.py').is_file() and (c/'database'/'schema').is_dir(): return c
    raise SystemExit('BEHZAD_AI root not found: src/core/database.py and database/schema are required')

ROOT=find_root()
for p in (ROOT, ROOT/'src'):
    if str(p) not in sys.path: sys.path.insert(0,str(p))
DB=ROOT/'database'/'behzad_ai.sqlite3'
if not DB.is_file(): raise SystemExit(f'Central SQLite database not found: {DB}')
STAMP=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
BACKUP=ROOT/'PROJECT_CONTROL'/'backups'/f'pre_stage{16}_install_{STAMP}'
BACKUP.mkdir(parents=True,exist_ok=True)
backup=BACKUP/'behzad_ai_pre_install.sqlite3'
src=sqlite3.connect(str(DB)); dst=sqlite3.connect(str(backup))
try: src.backup(dst); dst.commit()
finally: dst.close(); src.close()
PAYLOAD=HERE/'payload'
if not PAYLOAD.is_dir(): raise SystemExit(f'Payload missing: {PAYLOAD}')
for source in PAYLOAD.rglob('*'):
    if not source.is_file(): continue
    rel=source.relative_to(PAYLOAD); target=ROOT/rel
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        saved=BACKUP/'overwritten_files'/rel; saved.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(target,saved)
    shutil.copy2(source,target)
try:
    from src.core.database import Database
    from src.core.config import load_settings
    settings=load_settings(ROOT); db=Database(settings.database_path,settings.busy_timeout_ms)
    applied=db.initialize(ROOT/'database'/'schema'); health=db.health_check()
    if not health.get('ok'): raise RuntimeError(f'Database health check failed: {health}')
except Exception as exc:
    raise SystemExit(f'Install failed after backup; backup={backup}; reason={type(exc).__name__}: {exc}')
report={'package':16,'project_root':str(ROOT),'backup_directory':str(BACKUP),'database_backup':str(backup),'migrations_applied':applied,'database_health':health,'stage_status':'IN_PROGRESS','operational_acceptance':'AWAITING_REAL_DATA_AND_TERMUX_EVIDENCE'}
control=ROOT/'PROJECT_CONTROL'; control.mkdir(exist_ok=True)
report_path=control/f'16{16}_INSTALL_REPORT.json'; report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
