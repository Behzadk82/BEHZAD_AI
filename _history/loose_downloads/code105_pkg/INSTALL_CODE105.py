from __future__ import annotations
import datetime,os,pathlib,shutil,subprocess,sys
ROOT=pathlib.Path.cwd().resolve()
if not (ROOT/'src'/'indicators'/'registry.py').is_file(): raise SystemExit('ERROR: run from BEHZAD_AI project root')
PKG=pathlib.Path(__file__).resolve().parent
BACKUP=ROOT/'database'/'backups'/('pre_code105_'+datetime.datetime.now().strftime('%Y%m%dT%H%M%S')); BACKUP.mkdir(parents=True,exist_ok=True)
changed=[]
def write(path,content):
 backup=None
 if path.exists(): backup=BACKUP/(path.relative_to(ROOT).as_posix().replace('/','__')+'.bak'); shutil.copy2(path,backup)
 path.write_text(content,encoding='utf-8'); changed.append((path,backup))
try:
 module=ROOT/'src'/'indicators'/'stage02_iran_batch5.py'
 if module.exists(): raise RuntimeError('stage02_iran_batch5.py already exists; refusing overwrite')
 write(module,(PKG/'stage02_iran_batch5.py').read_text(encoding='utf-8'))
 registry=ROOT/'src'/'indicators'/'registry.py'; txt=registry.read_text(encoding='utf-8'); marker='# BEHZAD_CODE105_STAGE02_IRAN_BATCH5_REGISTRY_V1'
 if marker not in txt:
  anchor='MISSING_FUNCTIONS = sorted(set(INDICATORS) - set(FUNCTIONS))'
  if anchor not in txt: raise RuntimeError('registry insertion anchor not found')
  block='\n'+marker+'\nfrom . import stage02_iran_batch5 as _stage02_iran_batch5\nINDICATORS.update(_stage02_iran_batch5.INDICATORS)\nFUNCTIONS.update(_stage02_iran_batch5.FUNCTIONS)\n\n'
  write(registry,txt.replace(anchor,block+anchor,1))
 catalog=ROOT/'src'/'indicators'/'mother_catalog.py'; txt=catalog.read_text(encoding='utf-8'); marker='# BEHZAD_CODE105_STAGE02_IRAN_BATCH5_ALIASES_V1'
 if marker not in txt:
  anchor='    candidate = aliases.get(normalized, normalized)'
  if anchor not in txt: raise RuntimeError('mother catalog alias anchor not found')
  block='''    # BEHZAD_CODE105_STAGE02_IRAN_BATCH5_ALIASES_V1
    aliases.update({
        "تغییرات_شناوری": "IRAN_FREE_FLOAT_CHANGE",
        "نسبت_حجم_معاملات_به_سهام_شناور": "IRAN_VOLUME_TO_FREE_FLOAT_RATIO",
        "بازده_تعدیل_شده_با_سود_نقدی": "IRAN_DIVIDEND_ADJUSTED_RETURN",
        "بازده_شاخص_هم_وزن": "IRAN_EQUAL_WEIGHT_INDEX_RETURN",
        "همبستگی_نماد_با_شاخص_کل": "IRAN_SYMBOL_INDEX_CORRELATION",
    })
'''
  write(catalog,txt.replace(anchor,block+anchor,1))
 testfile=ROOT/'tests'/'test_code105_stage02_iran_batch5.py'; write(testfile,(PKG/'tests'/'test_code105_stage02_iran_batch5.py').read_text(encoding='utf-8'))
 env=dict(os.environ); env['PYTHONPATH']=str(ROOT)+(':'+env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
 for cmd in ([sys.executable,'-m','py_compile',str(module),str(registry),str(catalog)],[sys.executable,'-m','pytest','-q',str(testfile)],[sys.executable,'-m','pytest','-q']):
  result=subprocess.run(cmd,cwd=ROOT,env=env)
  if result.returncode: raise RuntimeError('validation failed: '+' '.join(cmd))
 sys.path.insert(0,str(ROOT)); from src.indicators.registry import CATALOG; from src.indicators.mother_catalog import build_mapped_catalog, normalize_name
 mapped={normalize_name(x['exact_name']):x for x in build_mapped_catalog(CATALOG)}
 expected={
  "تغییرات_شناوری":"IRAN_FREE_FLOAT_CHANGE",
  "نسبت_حجم_معاملات_به_سهام_شناور":"IRAN_VOLUME_TO_FREE_FLOAT_RATIO",
  "بازده_تعدیل_شده_با_سود_نقدی":"IRAN_DIVIDEND_ADJUSTED_RETURN",
  "بازده_شاخص_هم_وزن":"IRAN_EQUAL_WEIGHT_INDEX_RETURN",
  "همبستگی_نماد_با_شاخص_کل":"IRAN_SYMBOL_INDEX_CORRELATION",
 }
 for normalized,key in expected.items():
  item=mapped.get(normalized)
  if not item or item['implementation_key']!=key or item['implementation_status']!='implemented': raise RuntimeError('mother reference mapping failed: '+normalized)
 print('CODE 105 INSTALL: PASS'); print('STAGE02_IRAN_INDICATORS: 5/5 IMPLEMENTED AND MAPPED'); print('MOTHER_REFERENCES: 5/5'); print('DATABASE_MODIFIED: NO'); print('MIGRATION_ADDED: NO'); print('TRADING_SIGNALS: NONE'); print('FULL_TEST_SUITE: PASS')
except Exception as exc:
 for path,backup in reversed(changed):
  try:
   if backup and backup.exists(): shutil.copy2(backup,path)
   elif path.exists(): path.unlink()
  except Exception: pass
 print('CODE 105 FAILED — CHANGED FILES RESTORED'); print(type(exc).__name__+':',exc); raise
