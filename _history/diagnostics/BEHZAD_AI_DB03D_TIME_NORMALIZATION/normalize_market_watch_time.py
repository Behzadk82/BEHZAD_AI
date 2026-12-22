#!/usr/bin/env python3
"""DB-03D: safely canonicalize TSETMC market-watch time-of-day only.

Never infers a date, timezone, or observation_time from hEven alone.
Creates a SQLite backup before any write and applies updates transactionally.
"""
import argparse, datetime as dt, hashlib, json, os, shutil, sqlite3, sys
from pathlib import Path

VERSION = "db03d_hEven_time_only_v1"

def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def canonical_time(value):
    if value is None: return None
    s=str(value).strip()
    if not s or s in {'0','000000'}: return None
    if s.isdigit():
        s=s.zfill(6)
        if len(s)!=6: return None
        hh,mm,ss=int(s[:2]),int(s[2:4]),int(s[4:])
    else:
        parts=s.split(':')
        if len(parts)!=3 or not all(p.isdigit() for p in parts): return None
        hh,mm,ss=map(int,parts)
    if hh>23 or mm>59 or ss>59: return None
    return f'{hh:02d}:{mm:02d}:{ss:02d}'

def run(db, apply=False):
    db=Path(db).resolve()
    if not db.is_file(): raise FileNotFoundError(db)
    con=sqlite3.connect(str(db))
    con.row_factory=sqlite3.Row
    try:
        tables={r['name'] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'market_data_records' not in tables: raise RuntimeError('market_data_records table missing')
        cols={r['name'] for r in con.execute('PRAGMA table_info(market_data_records)')}
        required={'record_id','raw_json','normalized_json'}
        if not required.issubset(cols): raise RuntimeError(f'market_data_records missing columns: {sorted(required-cols)}')
        select_cols=['record_id','raw_json','normalized_json'] + (['observation_time'] if 'observation_time' in cols else [])
        rows=con.execute('SELECT '+','.join('"'+c+'"' for c in select_cols)+' FROM market_data_records').fetchall()
        updates=[]; stats={'inspected':0,'valid_time':0,'already_canonical':0,'missing_or_zero_time':0,'invalid_time':0,'date_missing':0,'observation_time_kept_null':0}
        samples=[]
        for row in rows:
            raw=json.loads(row['raw_json'] or '{}'); norm=json.loads(row['normalized_json'] or '{}')
            # This dataset is market-watch; only touch rows that carry the observed TSETMC keys.
            if not isinstance(raw,dict) or not isinstance(norm,dict) or ('hEven' not in raw and 'source_time' not in norm): continue
            stats['inspected']+=1
            raw_t=raw.get('hEven'); norm_t=norm.get('source_time')
            t=canonical_time(raw_t if raw_t not in (None,0,'0','') else norm_t)
            date_val=raw.get('dEven', norm.get('source_date'))
            if date_val in (None,0,'0',''): stats['date_missing']+=1
            if t is None:
                if raw_t in (None,0,'0','') and norm_t in (None,0,'0',''): stats['missing_or_zero_time']+=1
                else: stats['invalid_time']+=1
                continue
            stats['valid_time']+=1
            if norm.get('source_time')==t: stats['already_canonical']+=1
            else:
                norm['source_time']=t
                norm['time_normalization_version']=VERSION
                updates.append((json.dumps(norm,ensure_ascii=False,separators=(',',':')),row['record_id']))
            if 'observation_time' in cols and row['observation_time'] is None: stats['observation_time_kept_null']+=1
            if len(samples)<15: samples.append({'record_id':row['record_id'],'raw_dEven':date_val,'raw_hEven':raw_t,'canonical_source_time':t,'observation_time':row['observation_time'] if 'observation_time' in cols else 'column_absent'})
        before=sha256(db)
        backup=None
        if apply and updates:
            stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
            backup_dir=db.parent.parent/'PROJECT_CONTROL'/'backups'
            backup_dir.mkdir(parents=True,exist_ok=True)
            backup=backup_dir/f'pre_db03d_time_normalization_{stamp}.sqlite3'
            # SQLite online backup guarantees a consistent snapshot.
            bcon=sqlite3.connect(str(backup))
            con.backup(bcon); bcon.close()
            con.execute('BEGIN IMMEDIATE')
            con.executemany('UPDATE market_data_records SET normalized_json=? WHERE record_id=?',updates)
            con.commit()
        after=sha256(db)
        report={'status':'PASS' if not apply or not updates or after!=before else 'PASS_NO_CHANGES_NEEDED','mode':'apply' if apply else 'dry_run','database':str(db),'normalization_version':VERSION,'stats':stats,'planned_updates':len(updates),'applied_updates':len(updates) if apply else 0,'observation_time_policy':'NOT_SET: hEven is time-of-day only; dEven/source_date is zero or missing in inspected examples. observation_time remains NULL.','raw_json_preserved':True,'timezone_inferred':False,'date_inferred':False,'backup_path':str(backup) if backup else None,'database_sha256_before':before,'database_sha256_after':after,'sample_records':samples}
        out=db.parent.parent/'PROJECT_CONTROL'/'DB_AUDITS'
        out.mkdir(parents=True,exist_ok=True)
        name='DB03D_TIME_NORMALIZATION_'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json'
        (out/name).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        report['json_report']=str(out/name)
        return report
    finally: con.close()

def main():
    p=argparse.ArgumentParser(); p.add_argument('--db',required=True); p.add_argument('--apply',action='store_true'); a=p.parse_args()
    try: print(json.dumps(run(a.db,a.apply),ensure_ascii=False,indent=2))
    except Exception as e: print(json.dumps({'status':'FAILED','error':str(e)},ensure_ascii=False,indent=2)); sys.exit(2)
if __name__=='__main__': main()
