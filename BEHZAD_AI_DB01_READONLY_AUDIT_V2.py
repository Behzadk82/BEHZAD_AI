#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BEHZAD_AI DB-01 read-only audit, progress-visible edition.
Default mode: schema inventory + exact per-table COUNT(*), with live progress.
Optional --deep-check runs SQLite integrity_check and foreign_key_check.
Optional --hash computes full-file SHA256 before/after (slow for multi-GB DBs).
No schema/data writes, migrations, backup, restore, or installation.
Python 3.9+
"""
from __future__ import annotations
import argparse, csv, json, sqlite3, sys, time
from datetime import datetime
from pathlib import Path

DEFAULT_PROJECT = Path('/storage/emulated/0/Download/BEHZAD_AI')
DEFAULT_DB_RELATIVE = Path('database/behzad_ai.sqlite3')

def say(message):
    print(message, flush=True)

def qident(value):
    return '"' + value.replace('"', '""') + '"'

def sha256_file(path, chunk_size=4*1024*1024):
    import hashlib
    h = hashlib.sha256()
    with path.open('rb') as f:
        while True:
            b = f.read(chunk_size)
            if not b: break
            h.update(b)
    return h.hexdigest()

def open_ro(path):
    conn = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=60)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA query_only=ON')
    conn.execute('PRAGMA busy_timeout=60000')
    return conn

def dump_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding='utf-8')

def main():
    p = argparse.ArgumentParser(description='Read-only DB-01 audit with visible progress')
    p.add_argument('--project', default=str(DEFAULT_PROJECT))
    p.add_argument('--db', default='')
    p.add_argument('--output', default='')
    p.add_argument('--deep-check', action='store_true', help='Run full integrity_check and foreign_key_check; can be very slow')
    p.add_argument('--hash', action='store_true', help='Hash entire DB before/after; can be very slow for large DBs')
    a = p.parse_args()
    project = Path(a.project).expanduser()
    if not project.is_dir():
        say(f'ERROR: project directory not found: {project}'); return 2
    db = Path(a.db).expanduser() if a.db else project / DEFAULT_DB_RELATIVE
    if not db.is_file():
        say(f'ERROR: database not found: {db}'); return 3
    stamp = datetime.now().astimezone().strftime('%Y%m%dT%H%M%S%z')
    parent = Path(a.output).expanduser() if a.output else project.parent
    out = parent / f'BEHZAD_AI_DB01_READONLY_AUDIT_V2_{stamp}'
    out.mkdir(parents=True, exist_ok=False)
    started = time.time()
    result = {
        'audit_type':'READ_ONLY', 'project_root':str(project.resolve()), 'database':str(db.resolve()),
        'started_at':datetime.now().astimezone().isoformat(), 'database_size_bytes':db.stat().st_size,
        'sqlite_version':sqlite3.sqlite_version, 'tables':[], 'views':[], 'triggers':[], 'errors':[],
        'mode':{'exact_row_counts':True,'deep_integrity_checks':bool(a.deep_check),'full_sha256':bool(a.hash)},
        'safety':{'sqlite_uri_mode':'ro','pragma_query_only':True,'schema_changes':False,'data_changes':False,'migrations':False}
    }
    say('DB01 V2 STARTED — READ ONLY')
    say(f'DATABASE_SIZE_BYTES={result["database_size_bytes"]:,}')
    say('Opening SQLite database...')
    try:
        if a.hash:
            say('SHA256 before: calculating (may take a long time)...')
            result['database_sha256_before'] = sha256_file(db)
            say('SHA256 before: complete')
        conn = open_ro(db)
        try:
            result['journal_mode'] = conn.execute('PRAGMA journal_mode').fetchone()[0]
            result['foreign_keys_pragma'] = conn.execute('PRAGMA foreign_keys').fetchone()[0]
            result['page_count'] = conn.execute('PRAGMA page_count').fetchone()[0]
            result['page_size'] = conn.execute('PRAGMA page_size').fetchone()[0]
            result['freelist_count'] = conn.execute('PRAGMA freelist_count').fetchone()[0]
            objs = conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
            table_rows = [x for x in objs if x['type']=='table']
            result['views'] = [{'name':x['name'],'sql':x['sql']} for x in objs if x['type']=='view']
            result['triggers'] = [{'name':x['name'],'table':x['tbl_name'],'sql':x['sql']} for x in objs if x['type']=='trigger']
            result['object_counts'] = {'tables':len(table_rows),'views':len(result['views']),'triggers':len(result['triggers']),'indexes':sum(x['type']=='index' for x in objs)}
            say(f'SCHEMA READ: {len(table_rows)} tables found. Starting exact row counts...')
            for i, tr in enumerate(table_rows, 1):
                name = tr['name']; t0=time.time()
                say(f'[{i}/{len(table_rows)}] COUNT START: {name}')
                item={'name':name,'sql':tr['sql'],'columns':[],'foreign_keys':[],'indexes':[],'row_count':None,'count_status':'PENDING'}
                try:
                    item['row_count']=conn.execute(f'SELECT COUNT(*) FROM {qident(name)}').fetchone()[0]
                    item['count_status']='OK'
                    say(f'[{i}/{len(table_rows)}] COUNT DONE: {name} = {item["row_count"]:,} ({time.time()-t0:.1f}s)')
                except Exception as e:
                    item['count_status']='ERROR'; item['count_error']=repr(e)
                    say(f'[{i}/{len(table_rows)}] COUNT ERROR: {name}: {e}')
                for c in conn.execute(f'PRAGMA table_info({qident(name)})').fetchall():
                    item['columns'].append({'cid':c['cid'],'name':c['name'],'type':c['type'],'notnull':c['notnull'],'default':c['dflt_value'],'pk_position':c['pk']})
                for fk in conn.execute(f'PRAGMA foreign_key_list({qident(name)})').fetchall():
                    item['foreign_keys'].append({'id':fk['id'],'seq':fk['seq'],'referenced_table':fk['table'],'from_column':fk['from'],'to_column':fk['to'],'on_update':fk['on_update'],'on_delete':fk['on_delete'],'match':fk['match']})
                for ix in conn.execute(f'PRAGMA index_list({qident(name)})').fetchall():
                    info=conn.execute(f'PRAGMA index_info({qident(ix["name"])})').fetchall()
                    item['indexes'].append({'name':ix['name'],'unique':ix['unique'],'origin':ix['origin'],'partial':ix['partial'],'columns':[z['name'] for z in info]})
                result['tables'].append(item)
            result['empty_tables']=[x['name'] for x in result['tables'] if x['count_status']=='OK' and x['row_count']==0]
            result['count_errors']=[x['name'] for x in result['tables'] if x['count_status']!='OK']
            result['total_rows_sum_of_table_counts']=sum(x['row_count'] for x in result['tables'] if isinstance(x['row_count'],int))
            patterns={'instrument_identity':['instrument','symbol','company','issuer','identity'],'market_quotes':['quote','market_watch','market_data','price','trade','ohlc'],'history':['history','daily','bar','candle','index_history'],'raw_ingestion':['raw','payload','batch','ingestion','source','fetch','request'],'ownership':['shareholder','ownership','real','legal','investor'],'codal_documents':['codal','disclosure','document','announcement'],'financials':['financial','balance','income','cash_flow','statement'],'events':['event','capital_increase','dividend','assembly'],'news':['news','sentiment','article'],'derivatives_microstructure':['option','future','order_book','depth','timesales','footprint']}
            names=[x['name'] for x in result['tables']]
            result['table_name_coverage_hints']={k:[n for n in names if any(s in n.lower() for s in v)] for k,v in patterns.items()}
            if a.deep_check:
                say('DEEP CHECK: PRAGMA integrity_check started; this may take a long time...')
                try: result['integrity_check']=[r[0] for r in conn.execute('PRAGMA integrity_check').fetchall()]
                except Exception as e: result['integrity_check_error']=repr(e)
                say('DEEP CHECK: foreign_key_check started; this may take a long time...')
                try:
                    fks=conn.execute('PRAGMA foreign_key_check').fetchall()
                    result['foreign_key_check']=[dict(x) for x in fks[:10000]]
                    result['foreign_key_violation_count_returned']=len(fks)
                except Exception as e: result['foreign_key_check_error']=repr(e)
            else:
                result['integrity_check']='NOT_RUN (use --deep-check)'
                result['foreign_key_check']='NOT_RUN (use --deep-check)'
        finally:
            conn.close()
    except KeyboardInterrupt:
        say('INTERRUPTED BY USER. No database writes were issued. Partial metadata may not have been saved.')
        return 130
    except Exception as e:
        result['errors'].append(repr(e)); dump_json(out/'DB01_AUDIT.json',result)
        say(f'ERROR: {e}'); say(f'PARTIAL_REPORT={out}'); return 4
    if a.hash:
        say('SHA256 after: calculating (may take a long time)...')
        result['database_sha256_after']=sha256_file(db)
        result['database_hash_unchanged']=result['database_sha256_before']==result['database_sha256_after']
    else:
        result['database_sha256_before']='NOT_CALCULATED'; result['database_sha256_after']='NOT_CALCULATED'; result['database_hash_unchanged']='NOT_CHECKED'
    result['finished_at']=datetime.now().astimezone().isoformat(); result['elapsed_seconds']=round(time.time()-started,2)
    dump_json(out/'DB01_AUDIT.json',result)
    with (out/'TABLE_INVENTORY.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f); w.writerow(['table','row_count','count_status','column_count','foreign_key_count','index_count'])
        for x in result['tables']: w.writerow([x['name'],x['row_count'],x['count_status'],len(x['columns']),len(x['foreign_keys']),len(x['indexes'])])
    with (out/'COLUMN_INVENTORY.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f); w.writerow(['table','column','type','not_null','default','pk_position'])
        for x in result['tables']:
            for c in x['columns']: w.writerow([x['name'],c['name'],c['type'],c['notnull'],c['default'],c['pk_position']])
    with (out/'DB01_AUDIT_SUMMARY.txt').open('w',encoding='utf-8') as f:
        f.write('BEHZAD_AI DB-01 READ-ONLY AUDIT V2\n'+'='*72+'\n')
        f.write(f'Project: {result["project_root"]}\nDatabase: {result["database"]}\nSize bytes: {result["database_size_bytes"]}\n')
        f.write(f'Tables: {result["object_counts"]["tables"]}\nViews: {result["object_counts"]["views"]}\nTriggers: {result["object_counts"]["triggers"]}\nIndexes: {result["object_counts"]["indexes"]}\n')
        f.write(f'Sum of table row counts: {result["total_rows_sum_of_table_counts"]}\nEmpty tables: {len(result["empty_tables"])}\nCount errors: {len(result["count_errors"])}\n')
        f.write(f'Integrity check: {result.get("integrity_check")}\nForeign key check: {result.get("foreign_key_check")}\nElapsed seconds: {result["elapsed_seconds"]}\n')
        f.write('\nEMPTY TABLES\n'+'\n'.join('- '+x for x in result['empty_tables'])+'\n')
        f.write('\nTABLE NAME COVERAGE HINTS (heuristic only)\n')
        for k,v in result['table_name_coverage_hints'].items(): f.write(f'{k}: {", ".join(v) if v else "(no matching table name)"}\n')
        f.write('\nSAFETY\nRead-only connection; query_only enabled; no schema/data writes or migrations.\n')
    say('DB01_READONLY_AUDIT_V2: PASS')
    say(f'REPORT_DIR={out}')
    say(f'TABLES={result["object_counts"]["tables"]} ROWS_SUM={result["total_rows_sum_of_table_counts"]:,}')
    say(f'EMPTY_TABLES={len(result["empty_tables"])} ELAPSED={result["elapsed_seconds"]}s')
    say('Send DB01_AUDIT_SUMMARY.txt and DB01_AUDIT.json')
    return 0

if __name__=='__main__':
    raise SystemExit(main())
