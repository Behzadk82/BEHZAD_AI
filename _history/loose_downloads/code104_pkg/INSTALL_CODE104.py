from __future__ import annotations
import datetime, os, pathlib, shutil, subprocess, sys
ROOT=pathlib.Path.cwd().resolve()
if not (ROOT/'src'/'indicators'/'registry.py').is_file():
    raise SystemExit('ERROR: run from BEHZAD_AI project root')
PKG=pathlib.Path(__file__).resolve().parent
BACKUP=ROOT/'database'/'backups'/('pre_code104_'+datetime.datetime.now().strftime('%Y%m%dT%H%M%S'))
BACKUP.mkdir(parents=True,exist_ok=True)
changed=[]
def write(path,content):
    backup=None
    if path.exists():
        backup=BACKUP/(path.relative_to(ROOT).as_posix().replace('/','__')+'.bak')
        shutil.copy2(path,backup)
    path.write_text(content,encoding='utf-8')
    changed.append((path,backup))
try:
    module=ROOT/'src'/'indicators'/'stage02_iran_batch4.py'
    if module.exists(): raise RuntimeError('stage02_iran_batch4.py already exists; refusing overwrite')
    write(module,(PKG/'stage02_iran_batch4.py').read_text(encoding='utf-8'))
    registry=ROOT/'src'/'indicators'/'registry.py'
    txt=registry.read_text(encoding='utf-8')
    marker='# BEHZAD_CODE104_STAGE02_IRAN_BATCH4_REGISTRY_V1'
    if marker not in txt:
        anchor='MISSING_FUNCTIONS = sorted(set(INDICATORS) - set(FUNCTIONS))'
        if anchor not in txt: raise RuntimeError('registry insertion anchor not found')
        block=(f'\n{marker}\nfrom . import stage02_iran_batch4 as _stage02_iran_batch4\n'
               'INDICATORS.update(_stage02_iran_batch4.INDICATORS)\n'
               'FUNCTIONS.update(_stage02_iran_batch4.FUNCTIONS)\n\n')
        write(registry,txt.replace(anchor,block+anchor,1))
    catalog=ROOT/'src'/'indicators'/'mother_catalog.py'
    txt=catalog.read_text(encoding='utf-8')
    marker='# BEHZAD_CODE104_STAGE02_IRAN_BATCH4_ALIASES_V1'
    if marker not in txt:
        anchor='    candidate = aliases.get(normalized, normalized)'
        if anchor not in txt: raise RuntimeError('mother catalog alias anchor not found')
        block='''    # BEHZAD_CODE104_STAGE02_IRAN_BATCH4_ALIASES_V1
    aliases.update({
        "صف_خرید_و_صف_فروش": "IRAN_BUY_SELL_QUEUE_STATE",
        "نسبت_سفارش_خرید_به_فروش": "IRAN_BUY_SELL_ORDER_VOLUME_RATIO",
        "تغییر_مالکیت_حقیقی_و_حقوقی": "IRAN_RETAIL_INSTITUTIONAL_OWNERSHIP_CHANGE",
        "قدرت_سفارش_ها": "IRAN_ORDER_POWER_RATIO",
        "ارزش_معاملات_بلوکی": "IRAN_BLOCK_TRADE_VALUE",
    })
'''
        write(catalog,txt.replace(anchor,block+anchor,1))
    tests=ROOT/'tests'/'test_code104_stage02_iran_batch4.py'
    write(tests,(PKG/'tests'/'test_code104_stage02_iran_batch4.py').read_text(encoding='utf-8'))
    env=dict(os.environ); env['PYTHONPATH']=str(ROOT)+(':'+env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    for cmd in ([sys.executable,'-m','py_compile',str(module),str(registry),str(catalog)],
                [sys.executable,'-m','pytest','-q',str(tests)],
                [sys.executable,'-m','pytest','-q']):
        result=subprocess.run(cmd,cwd=ROOT,env=env)
        if result.returncode: raise RuntimeError('validation failed: '+' '.join(cmd))
    sys.path.insert(0,str(ROOT))
    from src.indicators.registry import CATALOG
    from src.indicators.mother_catalog import build_mapped_catalog
    mapped={x['exact_name']:x for x in build_mapped_catalog(CATALOG)}
    expected={
      'صف خرید و صف فروش':'IRAN_BUY_SELL_QUEUE_STATE',
      'نسبت سفارش خرید به فروش':'IRAN_BUY_SELL_ORDER_VOLUME_RATIO',
      'تغییر مالکیت حقیقی و حقوقی':'IRAN_RETAIL_INSTITUTIONAL_OWNERSHIP_CHANGE',
      'قدرت سفارش‌ها':'IRAN_ORDER_POWER_RATIO',
      'ارزش معاملات بلوکی':'IRAN_BLOCK_TRADE_VALUE',
    }
    for name,key in expected.items():
        item=mapped.get(name)
        if not item or item['implementation_key']!=key or item['implementation_status']!='implemented':
            raise RuntimeError('mother reference mapping failed: '+name)
    print('CODE 104 INSTALL: PASS')
    print('BACKUP:',BACKUP)
    print('STAGE02_IRAN_INDICATORS: 5/5 IMPLEMENTED AND MAPPED')
    print('MOTHER_REFERENCES: 5/5')
    print('DATABASE_MODIFIED: NO')
    print('MIGRATION_ADDED: NO')
    print('TRADING_SIGNALS: NONE')
    print('FULL_TEST_SUITE: PASS')
except Exception as exc:
    for path,backup in reversed(changed):
        try:
            if backup and backup.exists(): shutil.copy2(backup,path)
            elif path.exists(): path.unlink()
        except Exception: pass
    print('CODE 104 FAILED — CHANGED FILES RESTORED')
    print(type(exc).__name__+':',exc)
    raise
