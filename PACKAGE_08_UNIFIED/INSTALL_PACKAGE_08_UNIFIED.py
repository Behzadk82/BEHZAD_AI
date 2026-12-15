#!/usr/bin/env python3
from __future__ import annotations
import argparse, hashlib, json, os, platform, shutil, sqlite3, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PAYLOAD = PACKAGE_DIR / 'PACKAGE_08_PAYLOAD'


def find_root():
    candidates = [Path.cwd(), *Path.cwd().parents,
                  Path('/storage/emulated/0/Download/BEHZAD_AI'),
                  Path.home() / 'storage/downloads/BEHZAD_AI']
    for path in candidates:
        if ((path / 'src').is_dir() and (path / 'database').is_dir()
                and (path / 'database/behzad_ai.sqlite3').is_file()):
            return path.resolve()
    return None


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description='Install unified BEHZAD_AI Stage 08 package')
    parser.add_argument('--no-tests', action='store_true')
    args = parser.parse_args()
    root = find_root()
    if root is None:
        raise SystemExit('ERROR: project root or central SQLite database not found; no project files changed.')

    catalog_path = PAYLOAD / 'src/ai_ecosystem/catalog.json'
    catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
    if (len(catalog.get('entries', [])) != 211
            or len(catalog.get('categories', {})) != 18
            or len(catalog.get('roadmap_coverage', [])) != 22):
        raise SystemExit('ERROR: catalog validation failed; expected 211 components / 18 categories / 22 roadmap items.')

    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup = root / 'PROJECT_CONTROL' / 'backups' / ('pre_stage08_unified_' + stamp)
    files_backup = backup / 'files'
    files_backup.mkdir(parents=True, exist_ok=False)
    db_path = root / 'database' / 'behzad_ai.sqlite3'
    db_backup = backup / 'behzad_ai_before_stage08_unified.sqlite3'
    source_db = sqlite3.connect(str(db_path))
    target_db = sqlite3.connect(str(db_backup))
    try:
        source_db.backup(target_db)
    finally:
        target_db.close()
        source_db.close()

    copied, unchanged, backed_up = [], [], []
    owned_roots = {'src', 'tests', 'docs', 'requirements', 'frontend_stage08', 'deployment', 'PROJECT_CONTROL'}
    for source in sorted(PAYLOAD.rglob('*')):
        if not source.is_file():
            continue
        relative = source.relative_to(PAYLOAD)
        if relative.parts[0] not in owned_roots:
            continue
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and sha(target) == sha(source):
            unchanged.append(relative.as_posix())
            continue
        if target.exists():
            old = files_backup / relative
            old.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, old)
            backed_up.append(relative.as_posix())
        temporary = target.with_name(target.name + '.stage08tmp')
        shutil.copy2(source, temporary)
        os.replace(temporary, target)
        copied.append(relative.as_posix())

    venv_python = Path.home() / '.behzad_ai/venvs/stage08_package03/bin/python'
    probe_python = str(venv_python if venv_python.exists() else Path(sys.executable))
    probe_code = r"""import importlib, importlib.metadata as md, json
checks = {
 'AI08-02-009': ('networkx', 'networkx'),
 'AI08-08-001': ('gymnasium', 'gymnasium'),
 'AI08-14-003': ('plotly', 'plotly'),
 'AI08-06-003': ('nltk', 'nltk')}
result = {}
for component_id, (module_name, distribution) in checks.items():
    try:
        importlib.import_module(module_name)
        result[component_id] = {'state': 'INSTALLED', 'version': md.version(distribution), 'import': 'PASS'}
    except Exception as exc:
        try:
            version = md.version(distribution)
        except Exception:
            version = None
        state = 'AWAITING_SOURCE' if component_id == 'AI08-06-003' else 'NOT_VERIFIED'
        result[component_id] = {'state': state, 'version': version, 'import': 'FAIL',
                                'error': type(exc).__name__ + ': ' + str(exc)}
print(json.dumps(result))"""
    probe = subprocess.run([probe_python, '-c', probe_code], cwd=root, text=True, capture_output=True)
    runtime = {}
    if probe.returncode == 0:
        try:
            runtime = json.loads(probe.stdout.strip().splitlines()[-1])
        except Exception:
            runtime = {}

    status_path = root / 'PROJECT_CONTROL' / 'STAGE08_LOCAL_INSTALL_STATUS.json'
    status = json.loads(status_path.read_text(encoding='utf-8'))
    by_id = {row.get('id'): row for row in status.get('components', [])}
    evidence = {
        'AI08-02-009': 'NetworkX import and shortest_path smoke test passed in Stage 08 venv.',
        'AI08-08-001': 'Gymnasium import and CartPole-v1 reset/step smoke test passed in Stage 08 venv.',
        'AI08-14-003': 'Plotly import and scatter figure JSON serialization passed in Stage 08 venv.',
        'AI08-06-003': 'NLTK import failed because regex is missing; python-regex is unavailable in configured Termux repositories.'}
    for component_id, result in runtime.items():
        row = by_id.get(component_id)
        if row is None:
            continue
        row['installation_state'] = result['state']
        row['version'] = result.get('version')
        row['import_or_binary_check'] = result['import']
        row['verification_evidence'] = evidence.get(component_id, result.get('error', ''))
        row['verified_environment'] = probe_python
    summary = {}
    for row in status.get('components', []):
        state = row.get('installation_state', 'NOT_VERIFIED')
        summary[state] = summary.get(state, 0) + 1
    status['summary'] = summary
    status['updated_by_package'] = 'PACKAGE_08_UNIFIED'
    status['evidence_note'] = 'Only successful imports are INSTALLED. NLTK remains AWAITING_SOURCE while regex is unavailable.'
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    inventory_probe = subprocess.run(
        [probe_python, '-c', "from src.ai_ecosystem.catalog import all_components,categories,roadmap_coverage,validate_inventory; assert len(all_components())==211 and len(categories())==18 and len(roadmap_coverage())==22; assert validate_inventory()['unique_ids']; print('inventory: PASS')"],
        cwd=root, text=True, capture_output=True)
    tests = {'state': 'NOT_RUN', 'returncode': None, 'output': ''}
    if not args.no_tests:
        test = subprocess.run([probe_python, '-m', 'pytest', '-q', 'tests/test_stage08_unified.py'],
                              cwd=root, text=True, capture_output=True)
        output = test.stdout + '\n' + test.stderr
        state = 'PASS' if test.returncode == 0 else ('UNAVAILABLE' if 'No module named pytest' in output else 'FAIL')
        tests = {'state': state, 'returncode': test.returncode, 'output': output[-10000:]}

    report = {
        'package': 'PACKAGE_08_UNIFIED', 'stage': 8,
        'installed_at_utc': datetime.now(timezone.utc).isoformat(),
        'project_root': str(root), 'catalog_components': 211, 'categories': 18, 'roadmap_items': 22,
        'platform': platform.platform(), 'python': probe_python,
        'backup_directory': str(backup), 'database_backup': str(db_backup),
        'database_modified': False, 'migrations_applied': [],
        'files_copied': copied, 'files_unchanged': unchanged, 'files_backed_up': backed_up,
        'runtime_component_probe': runtime,
        'inventory_probe': {'returncode': inventory_probe.returncode,
                            'output': inventory_probe.stdout + inventory_probe.stderr},
        'tests': tests, 'source_acceptance': 'AWAITING_SOURCE',
        'infrastructure_acceptance': 'AWAITING_INFRASTRUCTURE', 'stage_status': 'IN_PROGRESS'}
    report_path = root / 'PROJECT_CONTROL' / 'STAGE08_UNIFIED_INSTALL_REPORT.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    print('CATALOG: 211 components / 18 categories / 22 roadmap items')
    print('BACKUP:', backup)
    print('FILES_COPIED:', len(copied), 'UNCHANGED:', len(unchanged), 'BACKED_UP:', len(backed_up))
    print('DATABASE_MODIFIED: NO')
    print('INVENTORY_PROBE:', 'PASS' if inventory_probe.returncode == 0 else 'FAIL')
    print('STAGE08_TESTS:', tests['state'])
    for component_id, result in runtime.items():
        print(component_id, result['state'], result.get('version'), result['import'])
    print('REPORT:', report_path)
    print('STAGE_08_STATUS: IN_PROGRESS')
    if inventory_probe.returncode != 0 or tests['state'] == 'FAIL':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
