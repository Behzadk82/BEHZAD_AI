#!/usr/bin/env python3
"""Read-only reconciliation audit for BEHZAD_AI Stage 02."""
from __future__ import annotations
import json, sqlite3, sys, re
from pathlib import Path
from datetime import datetime, timezone


def norm(s):
    s = str(s or '').strip().lower().replace('–','-').replace('—','-')
    s = re.sub(r'[^a-z0-9\u0600-\u06ff]+', '_', s)
    return re.sub(r'_+', '_', s).strip('_')


def table_exists(con, name):
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def table_count(con, name):
    if not table_exists(con, name): return None
    return con.execute('SELECT COUNT(*) FROM "' + name.replace('"','""') + '"').fetchone()[0]


def audit(project):
    project = Path(project).resolve()
    db = project / 'database' / 'behzad_ai.sqlite3'
    if not db.is_file():
        candidates = sorted((project/'database').glob('*.sqlite*'))
        if len(candidates) == 1: db = candidates[0]
        else: raise FileNotFoundError(f'Central SQLite database not uniquely found under {project}/database')
    sys.path.insert(0, str(project))
    from src.indicators.registry import CATALOG, FUNCTIONS, validate_registry
    from src.indicators.mother_catalog import mother_catalog, build_mapped_catalog

    with sqlite3.connect(str(db)) as con:
        con.row_factory = sqlite3.Row
        integrity = con.execute('PRAGMA integrity_check').fetchone()[0]
        fk = con.execute('PRAGMA foreign_key_check').fetchall()
        counts = {t: table_count(con,t) for t in (
            'mother_indicator_references','indicator_definitions',
            'mother_indicator_execution_registry','mother_indicator_execution_results',
            'indicator_values','instruments','market_observations')}
        status = {}
        refs = []
        if table_exists(con,'mother_indicator_references'):
            cols = [r['name'] for r in con.execute('PRAGMA table_info(mother_indicator_references)')]
            if 'implementation_status' in cols:
                status = {str(r[0]):r[1] for r in con.execute('SELECT implementation_status, COUNT(*) FROM mother_indicator_references GROUP BY implementation_status')}
            refs = [dict(r) for r in con.execute('SELECT * FROM mother_indicator_references ORDER BY reference_id')]
        defs = []
        if table_exists(con,'indicator_definitions'):
            defs = [dict(r) for r in con.execute('SELECT indicator_id,name FROM indicator_definitions ORDER BY indicator_id')]
        exec_rows = []
        if table_exists(con,'mother_indicator_execution_registry'):
            exec_rows = [dict(r) for r in con.execute('SELECT * FROM mother_indicator_execution_registry')]

    catalog = mother_catalog()
    mapped = build_mapped_catalog(CATALOG)
    db_ref_ids = {str(x.get('reference_id')) for x in refs}
    mapped_by_id = {x['reference_id']:x for x in mapped}
    implemented_db = [x for x in refs if str(x.get('implementation_status','')).lower() == 'implemented']
    duplicate_keys = {}
    for x in implemented_db:
        k=x.get('implementation_key')
        if k: duplicate_keys.setdefault(str(k),[]).append(x.get('reference_id'))
    duplicate_keys = {k:v for k,v in duplicate_keys.items() if len(v)>1}
    callable_names = set(FUNCTIONS)
    db_mapped_callable=[]
    db_missing_callable=[]
    for x in implemented_db:
        key=str(x.get('implementation_key') or '').upper()
        if key in callable_names: db_mapped_callable.append(x.get('reference_id'))
        else: db_missing_callable.append({'reference_id':x.get('reference_id'),'implementation_key':key})
    missing_db_refs = [x['reference_id'] for x in catalog if x['reference_id'] not in db_ref_ids]
    db_extra_refs = sorted(db_ref_ids - {x['reference_id'] for x in catalog})
    unmapped_live = [x for x in mapped if x['implementation_status'] != 'implemented']
    # Test evidence is deliberately lexical and labelled as indicative only.
    test_files = list((project/'tests').rglob('test_*.py')) if (project/'tests').exists() else []
    test_text='\n'.join(p.read_text(encoding='utf-8',errors='ignore') for p in test_files)
    test_hits=[]
    for x in catalog:
        n=norm(x['exact_name'])
        if n and n in norm(test_text): test_hits.append(x['reference_id'])
    report={
      'audit':'STAGE02_MOTHER_REGISTRY_RECONCILIATION_CODE106',
      'generated_at':datetime.now(timezone.utc).isoformat(),
      'project':str(project),'database':str(db),'database_read_only':True,
      'database_integrity':integrity,'foreign_key_errors':len(fk),
      'database_table_counts':counts,
      'source_mother_catalog_count':len(catalog),
      'source_registry':validate_registry(),
      'database_reference_count':len(refs),'database_reference_status_counts':status,
      'database_implemented_reference_count':len(implemented_db),
      'database_unique_implementation_keys':len({x.get('implementation_key') for x in implemented_db if x.get('implementation_key')}),
      'database_implemented_keys_resolving_to_callable':len(db_mapped_callable),
      'database_implemented_keys_not_resolving_to_callable':db_missing_callable,
      'database_duplicate_implementation_keys':duplicate_keys,
      'database_missing_reference_ids':missing_db_refs,
      'database_extra_reference_ids':db_extra_refs,
      'live_source_catalog_mapped_count':len(mapped)-len(unmapped_live),
      'live_source_catalog_unmapped_count':len(unmapped_live),
      'live_source_catalog_unmapped':[{k:x.get(k) for k in ('reference_id','exact_name','subgroup')} for x in unmapped_live],
      'database_execution_registry_rows':len(exec_rows),
      'test_files_count':len(test_files),
      'lexical_test_reference_hits_count':len(test_hits),
      'lexical_test_reference_hits':test_hits,
      'test_coverage_warning':'Lexical hits are not proof of independent numerical tests or acceptance coverage.',
      'live_data_validation':'NOT_ESTABLISHED_BY_THIS_AUDIT',
      'trading_signals':'NONE',
    }
    outdir=project/'reports'; outdir.mkdir(exist_ok=True)
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    jp=outdir/f'STAGE02_RECONCILIATION_CODE106_{stamp}.json'
    tp=outdir/f'STAGE02_RECONCILIATION_CODE106_{stamp}.txt'
    jp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    lines=[f"{k}: {json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v}" for k,v in report.items()]
    tp.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('STAGE02_RECONCILIATION_CODE106: COMPLETE')
    print(f'DATABASE_INTEGRITY: {integrity}')
    print(f'FOREIGN_KEY_ERRORS: {len(fk)}')
    print(f'MOTHER_CATALOG_SOURCE: {len(catalog)}')
    print(f'DATABASE_MOTHER_REFERENCES: {len(refs)}')
    print(f'DATABASE_IMPLEMENTED: {len(implemented_db)}')
    print(f'UNIQUE_IMPLEMENTATION_KEYS: {report["database_unique_implementation_keys"]}')
    print(f'IMPLEMENTED_KEYS_CALLABLE: {len(db_mapped_callable)}')
    print(f'IMPLEMENTED_KEYS_NOT_CALLABLE: {len(db_missing_callable)}')
    print(f'DATABASE_EXECUTION_REGISTRY_ROWS: {len(exec_rows)}')
    print(f'LIVE_CATALOG_MAPPED_BY_SOURCE_CODE: {report["live_source_catalog_mapped_count"]}')
    print(f'LIVE_CATALOG_UNMAPPED_BY_SOURCE_CODE: {report["live_source_catalog_unmapped_count"]}')
    print(f'LEXICAL_TEST_HITS_NOT_PROOF: {len(test_hits)}')
    print('DATABASE_MODIFIED: NO')
    print('TRADING_SIGNALS: NONE')
    print(f'JSON_REPORT: {jp}')
    print(f'TEXT_REPORT: {tp}')
    return report

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    try: audit(root)
    except Exception as e:
        print(f'STAGE02_RECONCILIATION_CODE106: FAILED: {type(e).__name__}: {e}')
        raise
