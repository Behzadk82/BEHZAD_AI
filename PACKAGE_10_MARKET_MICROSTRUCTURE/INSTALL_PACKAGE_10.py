#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, os, shutil, sqlite3, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

FILES = [
    'src/market_intelligence/microstructure.py',
    'src/market_intelligence/service.py',
    'database/schema/0019_market_microstructure_observations.sql',
    'tests/test_stage10_microstructure.py',
    'docs/STAGE10_MARKET_MICROSTRUCTURE_CATALOG.md',
    'docs/STAGE10_INSTALL.md',
    'PROJECT_CONTROL/PHASE10_STATUS.md',
]

def copy_sqlite_backup(source: Path, destination: Path):
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(source))
    dst = sqlite3.connect(str(destination))
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close(); src.close()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--project-root', default=os.getcwd())
    args = ap.parse_args()
    root = Path(args.project_root).expanduser().resolve()
    package = Path(__file__).resolve().parent
    if not (root / 'src/core/database.py').is_file() or not (root / 'database/schema').is_dir():
        raise SystemExit('ERROR: project root is not a BEHZAD_AI checkout')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup = root / 'PROJECT_CONTROL' / 'backups' / f'pre_stage10_{stamp}'
    backup.mkdir(parents=True, exist_ok=False)
    database = root / 'database' / 'behzad_ai.sqlite3'
    db_backup = backup / 'database' / 'behzad_ai_pre_stage10.sqlite3'
    if database.exists():
        copy_sqlite_backup(database, db_backup)
    saved = []
    try:
        for rel in FILES:
            source = package / rel
            if not source.is_file():
                raise RuntimeError(f'package file missing: {rel}')
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                old = backup / 'files' / rel
                old.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, old)
                saved.append((target, old))
            else:
                saved.append((target, None))
            shutil.copy2(source, target)

        sys.path.insert(0, str(root))
        from src.core.config import load_settings
        from src.core.database import Database
        settings = load_settings(root)
        db = Database(settings.database_path, settings.busy_timeout_ms)
        if not settings.database_path.exists():
            raise RuntimeError(f'central database not found: {settings.database_path}')
        applied = db.initialize(root / 'database' / 'schema')
        env = os.environ.copy()
        env['PYTHONPATH'] = str(root) + os.pathsep + env.get('PYTHONPATH', '')
        tests = subprocess.run(
            [sys.executable, '-m', 'pytest', '-q',
             'tests/test_stage10_microstructure.py', 'tests/test_market_intelligence.py'],
            cwd=root, env=env, text=True, capture_output=True
        )
        print(tests.stdout, end='')
        if tests.stderr:
            print(tests.stderr, file=sys.stderr, end='')
        if tests.returncode:
            raise RuntimeError(f'stage 10 test suite failed ({tests.returncode})')
        health = db.health_check()
        if not health.get('ok'):
            raise RuntimeError(f'database health check failed: {health}')
        report = {
            'package': '10', 'installed_at': datetime.now(timezone.utc).isoformat(),
            'backup': str(backup), 'database_backup': str(db_backup) if db_backup.exists() else None,
            'migrations_applied': applied, 'tests': 'PASS', 'database_health': health,
            'live_source_acceptance': 'AWAITING_SOURCE', 'stage_status': 'IN_PROGRESS'
        }
        report_path = root / 'PROJECT_CONTROL' / 'STAGE10_INSTALL_REPORT.json'
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('PACKAGE_10_INSTALL: PASS')
        print(f'BACKUP: {backup}')
        print('MIGRATIONS_APPLIED: ' + (', '.join(applied) if applied else 'NONE'))
        print('TESTS: PASS')
        print('LIVE_SOURCE_ACCEPTANCE: AWAITING_SOURCE')
        print('STAGE_STATUS: IN_PROGRESS')
        return 0
    except Exception as exc:
        for target, old in reversed(saved):
            if old and old.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(old, target)
            elif target.exists():
                target.unlink()
        if db_backup.exists():
            restored = database.with_suffix('.restore.sqlite3')
            copy_sqlite_backup(db_backup, restored)
            os.replace(restored, database)
        print(f'PACKAGE_10_INSTALL: FAILED: {exc}', file=sys.stderr)
        print(f'BACKUP: {backup}', file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
