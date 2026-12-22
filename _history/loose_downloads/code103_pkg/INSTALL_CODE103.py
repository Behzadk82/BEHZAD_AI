from __future__ import annotations
import datetime, os, pathlib, shutil, subprocess, sys
ROOT = pathlib.Path.cwd().resolve()
if not (ROOT / 'src' / 'indicators' / 'registry.py').is_file():
    raise SystemExit('ERROR: run from BEHZAD_AI project root')
PKG = pathlib.Path(__file__).resolve().parent
BACKUP = ROOT / 'database' / 'backups' / ('pre_code103_' + datetime.datetime.now().strftime('%Y%m%dT%H%M%S'))
BACKUP.mkdir(parents=True, exist_ok=True)
changed = []
def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = None
    if path.exists():
        backup = BACKUP / (path.relative_to(ROOT).as_posix().replace('/', '__') + '.bak')
        shutil.copy2(path, backup)
    path.write_text(content, encoding='utf-8')
    changed.append((path, backup))
try:
    module = ROOT / 'src' / 'indicators' / 'stage02_iran_batch3.py'
    if module.exists(): raise RuntimeError('stage02_iran_batch3.py already exists; refusing overwrite')
    write(module, (PKG / 'stage02_iran_batch3.py').read_text(encoding='utf-8'))
    registry = ROOT / 'src' / 'indicators' / 'registry.py'
    txt = registry.read_text(encoding='utf-8')
    marker = '# BEHZAD_CODE103_STAGE02_IRAN_BATCH3_REGISTRY_V1'
    if marker not in txt:
        anchor = 'MISSING_FUNCTIONS = sorted(set(INDICATORS) - set(FUNCTIONS))'
        if anchor not in txt: raise RuntimeError('registry insertion anchor not found')
        block = (f'\n{marker}\nfrom . import stage02_iran_batch3 as _stage02_iran_batch3\n'
                 'INDICATORS.update(_stage02_iran_batch3.INDICATORS)\n'
                 'FUNCTIONS.update(_stage02_iran_batch3.FUNCTIONS)\n\n')
        write(registry, txt.replace(anchor, block + anchor, 1))
    catalog = ROOT / 'src' / 'indicators' / 'mother_catalog.py'
    txt = catalog.read_text(encoding='utf-8')
    marker = '# BEHZAD_CODE103_STAGE02_IRAN_BATCH3_ALIASES_V1'
    if marker not in txt:
        anchor = '    candidate = aliases.get(normalized, normalized)'
        if anchor not in txt: raise RuntimeError('mother catalog alias anchor not found')
        block = '''    # BEHZAD_CODE103_STAGE02_IRAN_BATCH3_ALIASES_V1
    aliases.update({
        "نسبت_ارزش_معاملات_به_ارزش_بازار": "IRAN_TURNOVER_TO_MARKET_CAP_RATIO",
        "حجم_مشکوک": "IRAN_SUSPICIOUS_VOLUME_FLAG",
        "نسبت_حجم_امروز_به_میانگین_حجم_ماه": "IRAN_VOLUME_TO_MONTHLY_AVERAGE_RATIO",
        "تعداد_کدهای_فعال_خریدار": "IRAN_ACTIVE_BUYER_CODE_COUNT",
        "تعداد_کدهای_فعال_فروشنده": "IRAN_ACTIVE_SELLER_CODE_COUNT",
    })
'''
        write(catalog, txt.replace(anchor, block + anchor, 1))
    tests = ROOT / 'tests' / 'test_code103_stage02_iran_batch3.py'
    write(tests, (PKG / 'tests' / 'test_code103_stage02_iran_batch3.py').read_text(encoding='utf-8'))
    env = dict(os.environ); env['PYTHONPATH'] = str(ROOT) + (':' + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    for cmd in ([sys.executable, '-m', 'py_compile', str(module), str(registry), str(catalog)],
                [sys.executable, '-m', 'pytest', '-q', str(tests)],
                [sys.executable, '-m', 'pytest', '-q']):
        result = subprocess.run(cmd, cwd=ROOT, env=env)
        if result.returncode: raise RuntimeError('validation failed: ' + ' '.join(cmd))
    sys.path.insert(0, str(ROOT))
    from src.indicators.registry import CATALOG
    from src.indicators.mother_catalog import build_mapped_catalog
    mapped = {x['exact_name']: x for x in build_mapped_catalog(CATALOG)}
    expected = {
        'نسبت ارزش معاملات به ارزش بازار': 'IRAN_TURNOVER_TO_MARKET_CAP_RATIO',
        'حجم مشکوک': 'IRAN_SUSPICIOUS_VOLUME_FLAG',
        'نسبت حجم امروز به میانگین حجم ماه': 'IRAN_VOLUME_TO_MONTHLY_AVERAGE_RATIO',
        'تعداد کدهای فعال خریدار': 'IRAN_ACTIVE_BUYER_CODE_COUNT',
        'تعداد کدهای فعال فروشنده': 'IRAN_ACTIVE_SELLER_CODE_COUNT',
    }
    for name, key in expected.items():
        if mapped[name]['implementation_key'] != key or mapped[name]['implementation_status'] != 'implemented':
            raise RuntimeError('mother reference mapping failed: ' + name)
    print('CODE 103 INSTALL: PASS')
    print('BACKUP:', BACKUP)
    print('STAGE02_IRAN_INDICATORS: 5/5 IMPLEMENTED AND MAPPED')
    print('MOTHER_REFERENCES: 5/5')
    print('DATABASE_MODIFIED: NO')
    print('MIGRATION_ADDED: NO')
    print('TRADING_SIGNALS: NONE')
    print('FULL_TEST_SUITE: PASS')
except Exception as exc:
    for path, backup in reversed(changed):
        try:
            if backup and backup.exists(): shutil.copy2(backup, path)
            elif path.exists(): path.unlink()
        except Exception: pass
    print('CODE 103 FAILED — CHANGED FILES RESTORED')
    print(type(exc).__name__ + ':', exc)
    raise
