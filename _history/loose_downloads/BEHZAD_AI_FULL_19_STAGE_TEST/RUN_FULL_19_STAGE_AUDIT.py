#!/usr/bin/env python3
"""Non-destructive BEHZAD_AI 19-stage audit runner for Termux/Linux."""
from __future__ import annotations
import argparse, ast, datetime as dt, json, os, re, sqlite3, subprocess, sys, time
from pathlib import Path

STAGE_PATTERNS = {
 1: [r'test_stage01', r'test_instrument_identity', r'test_market_data_contracts', r'test_data\.py'],
 2: [r'test_indicators', r'test_code(?:97|98|99|100|101|102|103|104|105)', r'test_mother_execution'],
 3: [r'test_stage03', r'test_technical_analysis'],
 4: [r'test_package04', r'test_finance_bundle', r'test_code47'],
 5: [r'test_package05', r'test_phase05'],
 6: [r'test_stage06', r'test_completion_stage06_10'],
 7: [r'test_stage07', r'test_quantitative'],
 8: [r'test_stage08', r'test_ml_pipeline'],
 9: [r'test_stage09', r'test_quant_ai_sentiment'],
 10:[r'test_stage10', r'test_completion_stage06_10'],
 11:[r'test_stage11', r'test_completion_stage11_15'],
 12:[r'test_stage12'], 13:[r'test_stage13'], 14:[r'test_stage14', r'test_completion_stage11_15'],
 15:[r'test_stage15', r'test_completion_stage11_15'], 16:[r'test_stage16', r'test_completion_stage16_19'],
 17:[r'test_stage17', r'test_completion_stage16_19'], 18:[r'test_stage18', r'test_completion_stage16_19'],
 19:[r'test_stage19', r'test_completion_stage16_19'],
}


def discover_tests(tests_dir: Path):
    if not tests_dir.is_dir(): return []
    return sorted(p for p in tests_dir.glob('test_*.py') if '.pre_' not in p.name and p.is_file())


def stage_files(files):
    out = {}
    for stage, pats in STAGE_PATTERNS.items():
        found = [p.name for p in files if any(re.search(pat, p.name) for pat in pats)]
        out[str(stage)] = found
    return out


def db_audit(root: Path):
    candidates = [root/'database'/'behzad_ai.sqlite3', root/'database'/'behzad_ai.db']
    db = next((p for p in candidates if p.is_file()), None)
    result = {'database_found': bool(db), 'path': str(db.relative_to(root)) if db else None,
              'integrity_check': 'NOT_RUN', 'foreign_key_violations': None, 'tables': [], 'row_counts': {},
              'migration_tables': []}
    if not db: return result
    try:
        uri = db.resolve().as_uri() + '?mode=ro'
        con = sqlite3.connect(uri, uri=True, timeout=10)
        con.row_factory = sqlite3.Row
        result['integrity_check'] = con.execute('PRAGMA integrity_check').fetchone()[0]
        result['foreign_key_violations'] = len(con.execute('PRAGMA foreign_key_check').fetchall())
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        result['tables'] = tables
        for name in ['instruments','market_observations','company_documents','codal_extracted_statements',
                     'codal_extracted_statement_rows','indicator_values','indicator_value_outputs',
                     'technical_analysis_runs','financial_research_artifacts','quant_ai_sentiment_artifacts',
                     'market_intelligence_artifacts','data_quality_issues','source_checkpoints']:
            if name in tables:
                result['row_counts'][name] = con.execute('SELECT COUNT(*) FROM "'+name+'"').fetchone()[0]
        result['migration_tables'] = [t for t in tables if 'migration' in t.lower() or 'schema_version' in t.lower()]
        con.close()
    except Exception as e:
        result['error'] = f'{type(e).__name__}: {e}'
    return result


def syntax_audit(root: Path):
    ignored = {'.git','.venv','venv','__pycache__','.pytest_cache','node_modules','backups'}
    checked, errors = 0, []
    for p in root.rglob('*.py'):
        if any(part in ignored for part in p.parts) or '.pre_' in p.name:
            continue
        try:
            ast.parse(p.read_text(encoding='utf-8'), filename=str(p)); checked += 1
        except Exception as e:
            errors.append({'file': str(p.relative_to(root)), 'error': f'{type(e).__name__}: {e}'})
    return {'files_checked': checked, 'errors': errors, 'status': 'PASS' if not errors else 'FAIL'}


def main():
    ap = argparse.ArgumentParser(description='Run all existing BEHZAD_AI tests and read-only integrity checks.')
    ap.add_argument('--project', default='.', help='BEHZAD_AI project root (default: current directory)')
    ap.add_argument('--skip-pytest', action='store_true', help='Only run static and read-only DB checks')
    ap.add_argument('--pytest-timeout', type=int, default=7200, help='Maximum pytest runtime in seconds (default: 7200)')
    args = ap.parse_args()
    root = Path(args.project).expanduser().resolve()
    if not (root/'tests').is_dir():
        print(f'ERROR: tests/ not found under {root}', file=sys.stderr); return 2
    started = time.time(); files = discover_tests(root/'tests')
    stages = stage_files(files)
    syntax = syntax_audit(root)
    database = db_audit(root)
    pytest_result = {'status':'SKIPPED','return_code':None,'output':''}
    if not args.skip_pytest:
        env = os.environ.copy(); env['PYTHONDONTWRITEBYTECODE'] = '1'
        prior_pythonpath = env.get('PYTHONPATH', '')
        env['PYTHONPATH'] = str(root/'tests') + os.pathsep + str(root) + (os.pathsep + prior_pythonpath if prior_pythonpath else '')
        cmd = [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests']
        try:
            proc = subprocess.run(cmd, cwd=root, env=env, text=True, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=max(60, args.pytest_timeout))
            pytest_result = {'status':'PASS' if proc.returncode == 0 else 'FAIL',
                             'return_code':proc.returncode, 'output':proc.stdout[-30000:]}
        except FileNotFoundError:
            pytest_result = {'status':'UNAVAILABLE','return_code':None,'output':'pytest is not installed'}
        except subprocess.TimeoutExpired as e:
            partial = e.stdout.decode('utf-8', errors='replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
            pytest_result = {'status':'TIMEOUT','return_code':None,'output':partial[-30000:] + '\nTIMEOUT: pytest exceeded configured runtime.'}
    stage_results = {}
    for n, names in stages.items():
        stage_results[n] = {'test_files':names,
          'test_discovery':'FOUND' if names else 'NO_STAGE_SPECIFIC_TEST_FOUND',
          'suite_result':pytest_result['status'] if names else 'NOT_ESTABLISHED'}
    report = {
      'report_type':'BEHZAD_AI_FULL_19_STAGE_NON_DESTRUCTIVE_AUDIT',
      'generated_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
      'project_root':str(root), 'python_version':sys.version,
      'test_file_count':len(files), 'test_files':[p.name for p in files],
      'stage_results':stage_results, 'syntax_audit':syntax, 'database_audit':database,
      'pytest':pytest_result,
      'acceptance_policy':{
       'software_tests_do_not_prove_live_source_or_market_data_acceptance':True,
       'no_synthetic_market_data_is_created':True,
       'database_opened_read_only':True,
       'no_migrations_or_installers_are_executed':True,
       'stage_completion_requires_independent_source_and_operational_evidence':True},
      'elapsed_seconds':round(time.time()-started,2),
    }
    outdir = root/'PROJECT_CONTROL'/'FULL_19_STAGE_AUDIT'
    outdir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    json_path = outdir/f'FULL_19_STAGE_AUDIT_{stamp}.json'
    md_path = outdir/f'FULL_19_STAGE_AUDIT_{stamp}.md'
    json_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    lines = ['# گزارش آزمون جامع ۱۹ مرحله BEHZAD_AI','',f"زمان UTC: {report['generated_at_utc']}",
      f"تعداد فایل آزمون: {len(files)}",f"نتیجه pytest کل: {pytest_result['status']}",
      f"بررسی نحوی: {syntax['status']} — {syntax['files_checked']} فایل",'',
      '## وضعیت پوشش آزمون به تفکیک مرحله','', '| مرحله | فایل‌های آزمون شناسایی‌شده | نتیجه مجموعه |','|---:|---|---|']
    for n,v in stage_results.items():
        lines.append(f"| {n} | {', '.join(v['test_files']) or 'یافت نشد'} | {v['suite_result']} |")
    lines += ['', '## سلامت پایگاه داده (فقط خواندنی)',
      f"- فایل DB: {database['path'] or 'یافت نشد'}",f"- integrity_check: {database['integrity_check']}",
      f"- foreign_key violations: {database['foreign_key_violations']}",
      f"- جدول‌ها: {len(database['tables'])}",f"- شمار رکوردها: `{json.dumps(database['row_counts'],ensure_ascii=False)}`",'',
      '## خروجی pytest','', '```text', pytest_result['output'] or '(بدون خروجی)', '```','',
      '## محدودیت پذیرش','',
      '- این گزارش فقط آزمون‌های موجود در پروژه را اجرا می‌کند؛ نبود آزمون اختصاصی برای یک قابلیت، قبولی آن قابلیت نیست.',
      '- تست نرم‌افزاری جایگزین دریافت زنده TSETMC/Codal، داده صنعتی، سفارشات، مشتقات یا داده واقعی نیست.',
      '- دیتابیس با حالت read-only باز شده؛ هیچ migration، نصب بسته یا تغییر داده انجام نمی‌شود.',
      '- هیچ مرحله‌ای صرفاً با پاس‌شدن pytest، Completed اعلام نمی‌شود.']
    md_path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'pytest':pytest_result['status'],'test_file_count':len(files),
      'syntax':syntax['status'],'db_integrity':database['integrity_check'],
      'foreign_key_violations':database['foreign_key_violations'],
      'json_report':str(json_path),'markdown_report':str(md_path)},ensure_ascii=False,indent=2))
    return 0 if pytest_result['status'] in ('PASS','SKIPPED') and syntax['status']=='PASS' and database['integrity_check'] in ('ok','NOT_RUN') else 1

if __name__ == '__main__':
    raise SystemExit(main())
