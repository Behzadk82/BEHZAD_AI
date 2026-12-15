#!/usr/bin/env python3
"""Safe overlay installer for BEHZAD_AI Package 02. No DB migration is run."""
from __future__ import annotations
import argparse, datetime as dt, json, shutil, subprocess, sys
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
PAYLOAD = PACKAGE_ROOT / "payload"

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--project-root', required=True)
    ap.add_argument('--skip-tests', action='store_true')
    args=ap.parse_args()
    root=Path(args.project_root).expanduser().resolve()
    if not (root/'src'/'core'/'database.py').is_file() or not (root/'database'/'schema').is_dir():
        raise SystemExit('ERROR: project root is not a valid BEHZAD_AI installation')
    files=sorted(p for p in PAYLOAD.rglob('*') if p.is_file())
    if not files: raise SystemExit('ERROR: package payload is empty')
    stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup=root/'database'/'backups'/f'package02_preinstall_{stamp}'
    backup_files=backup/'files'
    backup_files.mkdir(parents=True,exist_ok=False)
    db_candidates=[root/'database'/'behzad_ai.sqlite3']
    for db in db_candidates:
        if db.is_file(): shutil.copy2(db,backup/db.name)
    copied=[]
    for src in files:
        rel=src.relative_to(PAYLOAD)
        dst=root/rel
        if dst.exists():
            target=backup_files/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(dst,target)
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(src,dst)
        copied.append(str(rel))
    report={
      'package':'PACKAGE_02_INDICATORS','status':'FILES_INSTALLED_TESTS_PENDING',
      'installed_at':dt.datetime.now(dt.timezone.utc).isoformat(),
      'project_root':str(root),'backup_directory':str(backup),
      'database_backup':str(backup/'behzad_ai.sqlite3') if (backup/'behzad_ai.sqlite3').exists() else None,
      'migrations_applied':[],'files_installed':copied
    }
    report_path=root/'PROJECT_CONTROL'/'PACKAGE_02_INSTALL_REPORT.json'
    report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    if not args.skip_tests:
        cmd=[sys.executable,'-m','pytest','-q','tests/test_indicators.py','tests/test_indicators_advanced.py','tests/test_stage02_integrated_registry.py','tests/test_stage02_mother_scope.py']
        run=subprocess.run(cmd,cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        report['tests']={'command':' '.join(cmd),'returncode':run.returncode,'output':run.stdout}
        report['status']='PASS' if run.returncode==0 else 'FAILED'
        report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(run.stdout,end='')
        if run.returncode: raise SystemExit(run.returncode)
    print('PACKAGE_02_INSTALL:',report['status'])
    print('DATABASE_MIGRATIONS: 0')
    print('BACKUP:',backup)
    print('REPORT:',report_path)

if __name__=='__main__': main()
