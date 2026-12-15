#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, os, shutil, sqlite3, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

FILES = [
    'src/market_intelligence/industry.py',
    'src/market_intelligence/service.py',
    'database/schema/0020_industry_company_observations.sql',
    'tests/test_stage11_industry.py',
    'docs/STAGE11_INDUSTRY_ANALYSIS_CATALOG.md',
    'docs/STAGE11_INSTALL.md',
    'PROJECT_CONTROL/PHASE11_STATUS.md',
]

def backup_sqlite(source: Path, destination: Path):
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(source)); dst = sqlite3.connect(str(destination))
    try:
        src.backup(dst); dst.commit()
    finally:
        dst.close(); src.close()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project-root', default=os.getcwd())
    args = parser.parse_args()
    root = Path(args.project_root).expanduser().resolve()
    package = Path(__file__).resolve().parent
    if not (root/'src/core/database.py').is_file() or not (root/'database/schema').is_dir():
        raise SystemExit('ERROR: project root is not a BEHZAD_AI checkout')
    database = root/'database'/'behzad_ai.sqlite3'
    if not database.is_file():
        raise SystemExit(f'ERROR: central SQLite database not found: {database}')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup = root/'PROJECT_CONTROL'/'backups'/f'pre_stage11_{stamp}'
    backup.mkdir(parents=True, exist_ok=False)
    db_backup = backup/'database'/'behzad_ai_pre_stage11.sqlite3'
    backup_sqlite(database, db_backup)
    saved = []
    try:
        for rel in FILES:
            source = package/rel
            if not source.is_file():
                raise RuntimeError(f'package file missing: {rel}')
            target = root/rel
            target.parent.mkdir(parents=True, exist_ok=True)
            old = None
            if target.exists():
                old = backup/'files'/rel
                old.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, old)
            saved.append((target, old))
            shutil.copy2(source, target)
        sys.path.insert(0, str(root))
        from src.core.config import load_settings
        from src.core.database import Database
        settings = load_settings(root)
        db = Database(settings.database_path, settings.busy_timeout_ms)
        if Path(settings.database_path).resolve() != database.resolve():
            raise RuntimeError(f'configured DB is not the central project DB: {settings.database_path}')
        applied = db.initialize(root/'database'/'schema')
        env = os.environ.copy(); env['PYTHONPATH'] = str(root)+os.pathsep+env.get('PYTHONPATH','')
        test = subprocess.run([sys.executable,'-m','pytest','-q',
            'tests/test_stage11_industry.py','tests/test_market_intelligence.py',
            'tests/test_stage10_microstructure.py'], cwd=root, env=env,
            text=True, capture_output=True)
        print(test.stdout, end='')
        if test.stderr: print(test.stderr, file=sys.stderr, end='')
        if test.returncode: raise RuntimeError(f'stage 11 test suite failed ({test.returncode})')
        health = db.health_check()
        if not health.get('ok'): raise RuntimeError(f'database health check failed: {health}')
        with db.connect() as conn:
            required = {'industry_company_observations','industry_analysis_runs'}
            present = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not required.issubset(present): raise RuntimeError('stage 11 tables missing after migration')
        report = {'package':'11','installed_at':datetime.now(timezone.utc).isoformat(),
            'backup':str(backup),'database_backup':str(db_backup),
            'migrations_applied':applied,'tests':'PASS','database_health':health,
            'live_source_acceptance':'AWAITING_SOURCE','stage_status':'IN_PROGRESS'}
        (root/'PROJECT_CONTROL'/'STAGE11_INSTALL_REPORT.json').write_text(
            json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print('PACKAGE_11_INSTALL: PASS')
        print(f'BACKUP: {backup}')
        print('MIGRATIONS_APPLIED: '+(', '.join(applied) if applied else 'NONE'))
        print('TESTS: PASS')
        print('LIVE_SOURCE_ACCEPTANCE: AWAITING_SOURCE')
        print('STAGE_STATUS: IN_PROGRESS')
        return 0
    except Exception as exc:
        for target, old in reversed(saved):
            if old and old.exists(): shutil.copy2(old,target)
            elif target.exists(): target.unlink()
        restored = database.with_suffix('.restore.sqlite3')
        backup_sqlite(db_backup, restored); os.replace(restored,database)
        print(f'PACKAGE_11_INSTALL: FAILED: {exc}',file=sys.stderr)
        print(f'BACKUP: {backup}',file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
