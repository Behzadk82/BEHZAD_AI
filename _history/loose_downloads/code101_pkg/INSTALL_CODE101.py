from __future__ import annotations
import datetime, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path.cwd().resolve()
if not (ROOT / 'src' / 'indicators' / 'registry.py').is_file():
    raise SystemExit('ERROR: run from BEHZAD_AI project root')
PKG = pathlib.Path(__file__).resolve().parent
BACKUP = ROOT / 'database' / 'backups' / ('pre_code101_' + datetime.datetime.now().strftime('%Y%m%dT%H%M%S'))
BACKUP.mkdir(parents=True, exist_ok=True)
changed = []

def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        target = BACKUP / (path.relative_to(ROOT).as_posix().replace('/', '__') + '.bak')
        shutil.copy2(path, target)
    else:
        target = None
    path.write_text(content, encoding='utf-8')
    changed.append((path, target))

try:
    module = ROOT / 'src' / 'indicators' / 'stage02_iran_batch1.py'
    if module.exists():
        raise RuntimeError('stage02_iran_batch1.py already exists; refusing overwrite')
    write(module, (PKG / 'stage02_iran_batch1.py').read_text(encoding='utf-8'))

    registry = ROOT / 'src' / 'indicators' / 'registry.py'
    text = registry.read_text(encoding='utf-8')
    marker = '# BEHZAD_CODE101_STAGE02_IRAN_BATCH1_REGISTRY_V1'
    if marker not in text:
        anchor = 'MISSING_FUNCTIONS = sorted(set(INDICATORS) - set(FUNCTIONS))'
        if anchor not in text:
            raise RuntimeError('registry insertion anchor not found')
        block = (f"\n{marker}\nfrom . import stage02_iran_batch1 as _stage02_iran_batch1\n"
                 "INDICATORS.update(_stage02_iran_batch1.INDICATORS)\n"
                 "FUNCTIONS.update(_stage02_iran_batch1.FUNCTIONS)\n\n")
        write(registry, text.replace(anchor, block + anchor, 1))

    catalog = ROOT / 'src' / 'indicators' / 'mother_catalog.py'
    text = catalog.read_text(encoding='utf-8')
    marker = '# BEHZAD_CODE101_STAGE02_IRAN_BATCH1_ALIASES_V1'
    if marker not in text:
        anchor = '    candidate = aliases.get(normalized, normalized)'
        if anchor not in text:
            raise RuntimeError('mother catalog alias anchor not found')
        block = '''    # BEHZAD_CODE101_STAGE02_IRAN_BATCH1_ALIASES_V1
    aliases.update({
        "قدرت_خرید_حقیقی_به_حقوقی": "IRAN_RETAIL_INSTITUTIONAL_BUYING_POWER",
        "قدرت_فروش_حقیقی_به_حقوقی": "IRAN_RETAIL_INSTITUTIONAL_SELLING_POWER",
        "سرانه_خرید_حقیقی": "IRAN_RETAIL_AVERAGE_BUY_VALUE",
        "سرانه_فروش_حقیقی": "IRAN_RETAIL_AVERAGE_SELL_VALUE",
        "نسبت_تعداد_خریداران_به_فروشندگان": "IRAN_BUYER_SELLER_COUNT_RATIO",
    })
'''
        write(catalog, text.replace(anchor, block + anchor, 1))

    tests = ROOT / 'tests' / 'test_code101_stage02_iran_batch1.py'
    write(tests, (PKG / 'tests' / 'test_code101_stage02_iran_batch1.py').read_text(encoding='utf-8'))
    env = dict(__import__('os').environ)
    env['PYTHONPATH'] = str(ROOT) + (':' + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    for cmd in ([sys.executable, '-m', 'py_compile', str(module), str(registry), str(catalog)],
                [sys.executable, '-m', 'pytest', '-q', str(tests)],
                [sys.executable, '-m', 'pytest', '-q']):
        result = subprocess.run(cmd, cwd=ROOT, env=env)
        if result.returncode:
            raise RuntimeError('validation failed: ' + ' '.join(cmd))

    sys.path.insert(0, str(ROOT))
    from src.indicators.registry import CATALOG
    from src.indicators.mother_catalog import build_mapped_catalog, mother_catalog
    mapped = build_mapped_catalog(CATALOG)
    wanted = {
        'قدرت خرید حقیقی به حقوقی': 'IRAN_RETAIL_INSTITUTIONAL_BUYING_POWER',
        'قدرت فروش حقیقی به حقوقی': 'IRAN_RETAIL_INSTITUTIONAL_SELLING_POWER',
        'سرانه خرید حقیقی': 'IRAN_RETAIL_AVERAGE_BUY_VALUE',
        'سرانه فروش حقیقی': 'IRAN_RETAIL_AVERAGE_SELL_VALUE',
        'نسبت تعداد خریداران به فروشندگان': 'IRAN_BUYER_SELLER_COUNT_RATIO',
    }
    by_name = {x['exact_name']: x for x in mapped}
    for name, key in wanted.items():
        if by_name[name]['implementation_key'] != key or by_name[name]['implementation_status'] != 'implemented':
            raise RuntimeError('mother reference mapping failed: ' + name)
    print('CODE 101 INSTALL: PASS')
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
    print('CODE 101 FAILED — CHANGED FILES RESTORED')
    print(type(exc).__name__ + ':', exc)
    raise
