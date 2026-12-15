#!/usr/bin/env python3
from __future__ import annotations
import argparse, hashlib, json, shutil, sqlite3, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OVERLAY = HERE / 'overlay'

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def fail(message: str, code: int = 2):
    print('PACKAGE_01_INSTALL: FAIL')
    print('ERROR:', message)
    raise SystemExit(code)

def main():
    ap = argparse.ArgumentParser(description='Install BEHZAD_AI Package 01 into the existing project root.')
    ap.add_argument('--project-root', required=True)
    args = ap.parse_args()
    root = Path(args.project_root).resolve()
    db_path = root / 'database' / 'behzad_ai.sqlite3'
    if not (root / 'main.py').is_file() or not (root / 'src/core/database.py').is_file():
        fail('Run this package from the existing BEHZAD_AI project root; main.py/src/core/database.py not found.')
    if not db_path.is_file():
        fail('Central SQLite database not found. Refusing to create or substitute a database.')
    if not OVERLAY.is_dir():
        fail('Package overlay directory is missing.')

    files = sorted(p for p in OVERLAY.rglob('*') if p.is_file())
    if not files:
        fail('Package overlay is empty.')

    # Verify the packaged bytes before touching the project.
    manifest_path = HERE / 'SHA256SUMS.json'
    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    except Exception as exc:
        fail(f'Cannot read package checksum manifest: {exc}')
    for rel, expected in manifest.items():
        packaged = OVERLAY / rel
        if not packaged.is_file() or sha256(packaged) != expected:
            fail(f'Package checksum mismatch: {rel}')

    # Refuse to replace an already-applied migration with different SQL.
    with sqlite3.connect(str(db_path)) as con:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        applied = {}
        if 'schema_migrations' in tables:
            applied = dict(con.execute('SELECT version, checksum FROM schema_migrations').fetchall())
    for version, checksum in applied.items():
        rel = f'database/schema/{version}'
        packaged = OVERLAY / rel
        current = root / rel
        candidate = packaged if packaged.is_file() else current
        if candidate.is_file() and sha256(candidate) != checksum:
            fail(f'Applied migration checksum conflict: {version}. No files or database were changed.')

    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup_dir = root / 'database' / 'backups' / f'package01_preinstall_{stamp}'
    file_backup = backup_dir / 'files'
    backup_dir.mkdir(parents=True, exist_ok=True)

    # SQLite online backup, not a filesystem copy of a potentially active DB.
    db_backup = backup_dir / 'behzad_ai_before_package01.sqlite3'
    try:
        src = sqlite3.connect(str(db_path))
        dst = sqlite3.connect(str(db_backup))
        try:
            src.backup(dst)
            dst.commit()
        finally:
            dst.close(); src.close()
    except Exception as exc:
        fail(f'SQLite backup failed; installation aborted: {exc}')

    # Snapshot all target files before overlaying them.
    existed = []
    for src_file in files:
        rel = src_file.relative_to(OVERLAY)
        target = root / rel
        if target.is_file():
            dest = file_backup / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, dest)
            existed.append(rel.as_posix())
    (backup_dir / 'existing_files.json').write_text(json.dumps(existed, ensure_ascii=False, indent=2), encoding='utf-8')

    created = []
    try:
        for src_file in files:
            rel = src_file.relative_to(OVERLAY)
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                created.append(rel.as_posix())
            shutil.copy2(src_file, target)

        sys.path.insert(0, str(root))
        from src.core.database import Database
        from src.core.config import load_settings
        settings = load_settings(root)
        if settings.database_path.resolve() != db_path.resolve():
            raise RuntimeError(f'Configured database path differs from central DB: {settings.database_path}')
        db = Database(db_path, settings.busy_timeout_ms)
        applied_now = db.initialize(root / 'database' / 'schema')
        from src.data.service import DataService
        service = DataService(db=db)
        registered_sources = service.register_default_sources()

        test_files = sorted(str(p.relative_to(root)) for p in (root / 'tests').glob('test_stage01_*.py'))
        if not test_files:
            raise RuntimeError('No stage-01 tests found after package overlay.')
        test_cmd = [sys.executable, '-m', 'pytest', '-q', *test_files]
        test = subprocess.run(test_cmd, cwd=root, text=True, capture_output=True)
        if test.returncode != 0:
            raise RuntimeError('Stage-01 tests failed:\n' + test.stdout[-12000:] + '\n' + test.stderr[-12000:])

        health = db.health_check()
        with db.connect() as con:
            fk = con.execute('PRAGMA foreign_key_check').fetchall()
            integrity = con.execute('PRAGMA integrity_check').fetchone()[0]
            migration_count = con.execute('SELECT COUNT(*) FROM schema_migrations').fetchone()[0]
        if not health.get('ok') or integrity != 'ok' or fk:
            raise RuntimeError(f'Database checks failed: health={health}, integrity={integrity}, foreign_keys={len(fk)}')

        report = {
            'package': 'PACKAGE_01_DATA_INFRASTRUCTURE',
            'installed_at': datetime.now(timezone.utc).isoformat(),
            'status': 'LOCAL_INSTALL_AND_TESTS_PASS_LIVE_ACCEPTANCE_PENDING',
            'project_root': str(root),
            'central_database': str(db_path),
            'database_backup': str(db_backup),
            'file_backup_directory': str(file_backup),
            'migrations_applied_now': applied_now,
            'migration_count': migration_count,
            'registered_default_sources': registered_sources,
            'database_integrity_check': integrity,
            'foreign_key_violations': len(fk),
            'tests': {'command': ' '.join(test_cmd), 'returncode': test.returncode, 'output': test.stdout.strip()},
            'live_acceptance': 'PENDING_TERMUX_NETWORK_RUN',
        }
        report_path = root / 'PROJECT_CONTROL' / 'PACKAGE_01_INSTALL_REPORT.json'
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('PACKAGE_01_INSTALL: PASS')
        print('DATABASE_BACKUP:', db_backup)
        print('MIGRATIONS_APPLIED:', len(applied_now))
        print('MIGRATION_COUNT:', migration_count)
        print('TESTS:', test.stdout.strip().splitlines()[-1] if test.stdout.strip() else 'PASS')
        print('DATABASE_INTEGRITY:', integrity)
        print('FOREIGN_KEY_VIOLATIONS:', len(fk))
        print('LIVE_ACCEPTANCE: PENDING_TERMUX_NETWORK_RUN')
        print('REPORT:', report_path)
        return 0
    except Exception as exc:
        # Roll back target files and restore the database from the online backup.
        for rel in created:
            (root / rel).unlink(missing_ok=True)
        for rel in existed:
            src_file = file_backup / rel
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if src_file.is_file():
                shutil.copy2(src_file, target)
        try:
            src = sqlite3.connect(str(db_backup)); dst = sqlite3.connect(str(db_path))
            try:
                src.backup(dst); dst.commit()
            finally:
                dst.close(); src.close()
        except Exception as restore_exc:
            print('CRITICAL_DATABASE_RESTORE_ERROR:', restore_exc)
        fail(f'{exc}\nRollback attempted. Backup retained at {backup_dir}', 1)

if __name__ == '__main__':
    raise SystemExit(main())
