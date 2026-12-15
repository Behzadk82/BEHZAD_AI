from pathlib import Path
import shutil, sys, subprocess, datetime, json, hashlib

HERE=Path(__file__).resolve().parent
ROOT=next((p for p in (HERE.parent,*HERE.parents) if (p/'src'/'core'/'database.py').is_file() and (p/'database'/'schema').is_dir()),None)
if ROOT is None: raise SystemExit('BEHZAD_AI root not found; extract this package inside the project root')
required=['0015_market_sentiment_behavior.sql','0016_market_sentiment_source_monitoring.sql','0017_market_sentiment_quality_assessments.sql','0018_market_sentiment_llm_runs.sql','0021_market_sentiment_operational_completion.sql']
missing=[x for x in required if not (HERE/'database'/'schema'/x).is_file()]
if missing: raise SystemExit('Package incomplete: '+', '.join(missing))
checksums=json.loads((HERE/'PACKAGE_09_SHA256.json').read_text(encoding='utf-8'))
for rel,expected in checksums.items():
    member=HERE/rel
    if not member.is_file(): raise SystemExit('Package checksum member missing: '+rel)
    actual=hashlib.sha256(member.read_bytes()).hexdigest()
    if actual != expected: raise SystemExit('Package checksum mismatch: '+rel)
rels=[
 'src/market_sentiment','scripts/stage09_source_admin.py',
 'database/schema/0015_market_sentiment_behavior.sql',
 'database/schema/0016_market_sentiment_source_monitoring.sql',
 'database/schema/0017_market_sentiment_quality_assessments.sql',
 'database/schema/0018_market_sentiment_llm_runs.sql',
 'database/schema/0021_market_sentiment_operational_completion.sql',
 'tests/test_stage09_market_sentiment.py','tests/test_stage09_quality.py',
 'tests/test_stage09_operational_completion.py','tests/test_stage09_nlp.py',
 'tests/test_stage09_source_admin.py','tests/test_core.py','tests/test_data.py',
 'tests/test_indicators.py','tests/test_indicators_advanced.py',
 'docs/PHASE09_MARKET_SENTIMENT_CATALOG.md','docs/PHASE09_SOURCE_READINESS.md',
 'docs/STAGE09_INSTALL.md','docs/STAGE09_SOURCE_RUNTIME.md','docs/STAGE09_QUALITY_GATES.md',
 'docs/STAGE09_OPERATIONAL_COMPLETION.md','docs/STAGE09_IRAN_SOURCE_READINESS_2026-12-14.md',
 'docs/STAGE09_NLP_PROVIDER.md','docs/STAGE09_SOURCE_OPERATIONS.md',
 'docs/STAGE09_FINAL_ACCEPTANCE.md'
]
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
backup=ROOT/'PROJECT_CONTROL'/'backups'/('pre_stage09_unified_'+stamp); backup.mkdir(parents=True,exist_ok=True)
changed=[]; db_backup=None; db_path=None
try:
    sys.path.insert(0,str(ROOT))
    from src.core.config import load_settings
    from src.core.database import Database
    settings=load_settings(ROOT); db=Database(settings.database_path,settings.busy_timeout_ms); db_path=settings.database_path
    if db_path.exists(): db_backup=db.backup(backup/'database')
    for rel in rels:
        src=HERE/rel; dst=ROOT/rel
        if not src.exists(): raise FileNotFoundError(f'Package member missing: {rel}')
        if dst.exists():
            b=backup/rel; b.parent.mkdir(parents=True,exist_ok=True)
            if dst.is_dir(): shutil.copytree(dst,b)
            else: shutil.copy2(dst,b)
        if src.is_dir():
            if dst.exists(): shutil.rmtree(dst)
            shutil.copytree(src,dst)
        else:
            dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,dst)
        changed.append(rel)
    applied=db.initialize(ROOT/'database'/'schema')
    tests=subprocess.run([sys.executable,'-m','pytest','-q',
        str(ROOT/'tests'/'test_stage09_market_sentiment.py'),
        str(ROOT/'tests'/'test_stage09_quality.py'),
        str(ROOT/'tests'/'test_stage09_operational_completion.py'),
        str(ROOT/'tests'/'test_stage09_nlp.py'),
        str(ROOT/'tests'/'test_stage09_source_admin.py'),
        str(ROOT/'tests'/'test_core.py'),str(ROOT/'tests'/'test_data.py'),
        str(ROOT/'tests'/'test_indicators.py'),str(ROOT/'tests'/'test_indicators_advanced.py')],cwd=str(ROOT))
    health=db.health_check()
    report={'package':'PACKAGE_09_MARKET_SENTIMENT_UNIFIED','version':'R5','backup':str(backup),
      'database_backup':str(db_backup) if db_backup else None,'changed':changed,
      'migrations_applied':applied,'tests_exit_code':tests.returncode,'database_health':health,
      'live_source_acceptance':'AWAITING_SOURCE','stage_status':'IN_PROGRESS' if tests.returncode==0 and health.get('ok') else 'FAILED',
      'created_at':stamp}
    report_path=ROOT/'PROJECT_CONTROL'/'STAGE09_COMPLETION_INSTALL_REPORT.json'
    report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    if tests.returncode or not health.get('ok'): raise RuntimeError('Stage 09 tests or database health check failed')
    print('PACKAGE_09_INSTALL: PASS'); print('BACKUP:',backup); print('DATABASE_BACKUP:',db_backup or 'NOT_REQUIRED')
    print('MIGRATIONS_APPLIED:',', '.join(applied) if applied else 'NONE')
    print('TESTS: PASS'); print('DATABASE_HEALTH:',health['integrity'])
    print('LIVE_SOURCE_ACCEPTANCE: AWAITING_SOURCE'); print('STAGE_STATUS: IN_PROGRESS')
except Exception:
    for rel in reversed(changed):
        dst=ROOT/rel; b=backup/rel
        if dst.is_dir(): shutil.rmtree(dst)
        elif dst.exists(): dst.unlink()
        if b.exists():
            dst.parent.mkdir(parents=True,exist_ok=True)
            if b.is_dir(): shutil.copytree(b,dst)
            else: shutil.copy2(b,dst)
    if db_backup and db_path and db_backup.exists(): shutil.copy2(db_backup,db_path)
    raise
