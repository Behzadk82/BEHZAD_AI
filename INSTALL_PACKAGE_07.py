#!/usr/bin/env python3
"""Safe installer for BEHZAD_AI Package 07: quantitative/statistical models."""
from __future__ import annotations
import hashlib, json, re, shutil, sqlite3, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PAYLOAD=ROOT/'PACKAGE_07_PAYLOAD'
DB=ROOT/'database'/'behzad_ai.sqlite3'
MIGRATION='0014_quantitative_model_runs.sql'
COMPAT=('tests/test_core.py','tests/test_data.py','tests/test_indicators.py','tests/test_indicators_advanced.py')
def stamp(): return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def backup(src,dst):
 dst.parent.mkdir(parents=True,exist_ok=True); a=sqlite3.connect(str(src)); b=sqlite3.connect(str(dst))
 try: a.backup(b); b.commit()
 finally: b.close(); a.close()
def dbcheck(path):
 c=sqlite3.connect(str(path))
 try:
  integrity=c.execute('PRAGMA integrity_check').fetchone()[0]; fk=c.execute('PRAGMA foreign_key_check').fetchall()
  versions=[r[0] for r in c.execute('SELECT version FROM schema_migrations ORDER BY version')] if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone() else []
  return integrity,fk,versions
 finally: c.close()
def main():
 report={'package':'PACKAGE_07_QUANTITATIVE','status':'FAILED','stage_status':'In_progress','source_acceptance':'Awaiting_source','started_at':datetime.now(timezone.utc).isoformat()}
 if not (ROOT/'src/core/database.py').is_file() or not DB.is_file(): raise SystemExit('ERROR: run from BEHZAD_AI root; central SQLite database is required.')
 manifest=json.loads((PAYLOAD/'PACKAGE_07_MANIFEST.json').read_text(encoding='utf-8'))
 for item in manifest['files']:
  rel=Path(item['path']); src=PAYLOAD/rel
  if rel.is_absolute() or '..' in rel.parts or not src.is_file() or digest(src)!=item['sha256']: raise SystemExit(f'ERROR: unsafe/missing/checksum mismatch: {rel}')
 integrity,fk,versions=dbcheck(DB)
 if integrity!='ok' or fk: raise SystemExit(f'DATABASE_PRECHECK_FAIL integrity={integrity} fk={len(fk)}')
 backup_root=ROOT/'database/backups'/f'pre_package07_{stamp()}'; backup_root.mkdir(parents=True,exist_ok=False)
 db_backup=backup_root/'behzad_ai_before_package07.sqlite3'; backup(DB,db_backup); touched=set(); created=set()
 try:
  for item in manifest['files']:
   rel=Path(item['path']); src=PAYLOAD/rel; dst=ROOT/rel; dst.parent.mkdir(parents=True,exist_ok=True)
   if dst.exists():
    saved=backup_root/'project_files'/rel; saved.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(dst,saved); touched.add(rel)
   else: created.add(rel)
   shutil.copy2(src,dst)
  core=ROOT/'tests/test_core.py'
  if core.exists():
   old=core.read_text(encoding='utf-8')
   new=re.sub(r'("0013_macro_economic_data\.sql"\s*)\]',r'\1, "0014_quantitative_model_runs.sql"]',old)
   if new!=old:
    saved=backup_root/'project_files/tests/test_core.py'; saved.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(core,saved); touched.add(Path('tests/test_core.py')); core.write_text(new,encoding='utf-8')
  for rels in COMPAT:
   p=ROOT/rels
   if not p.exists(): continue
   old=p.read_text(encoding='utf-8'); new=re.sub(r'(migration_count["\']?\]\s*,\s*)13\b',r'\g<1>14',old)
   if new!=old:
    saved=backup_root/'project_files'/rels; saved.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,saved); touched.add(Path(rels)); p.write_text(new,encoding='utf-8')
  sys.path.insert(0,str(ROOT)); from src.core.database import Database
  applied=Database(DB).initialize(ROOT/'database/schema')
  integrity,fk,versions=dbcheck(DB)
  if integrity!='ok' or fk or MIGRATION not in versions: raise RuntimeError(f'post-migration database validation failed: {integrity}, fk={len(fk)}')
  proc=subprocess.run([sys.executable,'-m','pytest','-q'],cwd=ROOT,capture_output=True,text=True,timeout=1200)
  report['pytest_exit_code']=proc.returncode; report['pytest_output']=(proc.stdout+'\n'+proc.stderr)[-35000:]
  if proc.returncode: raise RuntimeError('full pytest suite failed')
  integrity,fk,versions=dbcheck(DB)
  report.update(status='PASS',installer_result='PACKAGE_07_INSTALL: PASS',database_backup=str(db_backup),migrations_applied=applied,migration_count=len(versions),database_integrity=integrity,foreign_key_violations=len(fk),source_acceptance='Awaiting_source',stage_status='In_progress',finished_at=datetime.now(timezone.utc).isoformat())
 except Exception as exc:
  for rel in sorted(touched,key=lambda x:len(x.parts),reverse=True):
   saved=backup_root/'project_files'/rel; dst=ROOT/rel
   if saved.exists(): dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(saved,dst)
  for rel in created:
   dst=ROOT/rel
   if dst.is_file(): dst.unlink()
  backup(db_backup,DB); report.update(error=str(exc),rollback='completed',finished_at=datetime.now(timezone.utc).isoformat())
  rp=ROOT/'PROJECT_CONTROL/PACKAGE_07_INSTALL_REPORT.json'; rp.parent.mkdir(parents=True,exist_ok=True); rp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
  print('PACKAGE_07_INSTALL: FAIL'); print('ROLLBACK: COMPLETED'); print('ERROR:',exc); print('REPORT:',rp); raise SystemExit(1)
 rp=ROOT/'PROJECT_CONTROL/PACKAGE_07_INSTALL_REPORT.json'; rp.parent.mkdir(parents=True,exist_ok=True); rp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print('PACKAGE_07_INSTALL: PASS'); print('DATABASE_BACKUP:',db_backup); print('MIGRATIONS_APPLIED:',applied); print('MIGRATION_COUNT:',len(versions)); print('DATABASE_INTEGRITY:',integrity); print('FOREIGN_KEY_VIOLATIONS:',len(fk)); print('TESTS:',next((x.strip() for x in (proc.stdout+'\n'+proc.stderr).splitlines() if ' passed' in x),'pytest passed')); print('SOURCE_ACCEPTANCE: AWAITING_SOURCE'); print('STAGE_07_STATUS: IN_PROGRESS'); print('REPORT:',rp)
if __name__=='__main__': main()
