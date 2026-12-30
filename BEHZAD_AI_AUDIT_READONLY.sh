#!/data/data/com.termux/files/usr/bin/bash
# BEHZAD_AI inventory: read project files and a temporary COPY of SQLite only.
if ! command -v python >/dev/null 2>&1; then
  printf '\nPython پیدا نشد. ابتدا این دستور را اجرا کنید: pkg install python\n'
  exit 1
fi
python - <<'PY'
import os, sys, re, json, time, hashlib, sqlite3, tempfile, shutil, subprocess
from pathlib import Path
from datetime import datetime, timezone

project = Path(os.environ.get('BEHZAD_PROJECT', '/storage/emulated/0/Download/BEHZAD_AI'))
outdir = Path(os.environ.get('BEHZAD_REPORT_DIR', '/storage/emulated/0/Download'))
if not project.is_dir():
    print('\nپوشه پروژه پیدا نشد یا مجوز دسترسی ندارد:', project)
    print('در صورت نیاز termux-setup-storage را اجرا و مجوز را تأیید کنید.')
    sys.exit(1)
if not outdir.is_dir():
    print('پوشه ذخیره گزارش در دسترس نیست:', outdir); sys.exit(1)
stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
output = outdir / ('BEHZAD_AI_FULL_AUDIT_' + stamp + '.txt')
# Limits protect phone storage. Every omission is explicitly recorded.
MAX_TEXT_FILE = 1500 * 1024
MAX_TEXT_TOTAL = 36 * 1024 * 1024
MAX_ENTRIES = 100000
TEXT_SUFFIXES = {'.py','.sql','.md','.rst','.toml','.ini','.cfg','.yaml','.yml','.js','.jsx','.ts','.tsx','.html','.css','.sh'}
SKIP_DIRS = {'.git','node_modules','.venv','venv','__pycache__','.pytest_cache','.mypy_cache','.ruff_cache','dist','build','backups','backup','.gradle'}
SECRET_NAME = re.compile(r'(^\.env($|\.)|(^|[._-])(secret|secrets|credential|credentials|private[_-]?key)([._-]|$)|\.(pem|key|p12|pfx|jks|keystore)$)', re.I)
SECRET_LINE = re.compile(r'(password|passwd|api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|private[_-]?key|authorization)\s*[:=]', re.I)
PEM_START = re.compile(r'-----BEGIN .*PRIVATE KEY-----')
PEM_END = re.compile(r'-----END .*PRIVATE KEY-----')

def clean(text):
    result=[]; private=False
    for line in text.splitlines():
        if PEM_START.search(line):
            private=True; result.append('[REDACTED PRIVATE KEY BLOCK]'); continue
        if private:
            if PEM_END.search(line): private=False
            continue
        if SECRET_LINE.search(line):
            result.append('[REDACTED POSSIBLE SECRET LINE]'); continue
        result.append(line)
    return '\n'.join(result)

def q(name): return '"' + str(name).replace('"', '""') + '"'
def db_state(base):
    result=[]
    for p in (base, Path(str(base)+'-wal'), Path(str(base)+'-shm')):
        try:
            st=p.stat(); result.append((p.name,st.st_size,st.st_mtime_ns))
        except FileNotFoundError: result.append((p.name,None,None))
    return result

def timed(conn, sql, seconds=15):
    started=time.monotonic()
    conn.set_progress_handler(lambda: 1 if time.monotonic()-started > seconds else 0, 10000)
    try: return conn.execute(sql).fetchall()
    finally: conn.set_progress_handler(None,0)

files=[]; databases=[]; problems=[]; excluded=[]; total_size=0
with output.open('x', encoding='utf-8') as report:
    def put(s=''):
        report.write(str(s)+'\n')
    print('در حال بررسی پروژه و ساخت گزارش؛ لطفاً تا پایان صبر کنید...', flush=True)
    put('BEHZAD_AI READ-ONLY PROJECT INVENTORY — ONE TXT')
    put('created_local: '+datetime.now().astimezone().isoformat())
    put('project: '+str(project))
    put('NOTE: Source files are read only. SQLite is inspected only in a temporary copy.')
    put('NOTE: This report includes project source and schema. Review it before sharing.')
    put('NOTE: Redaction is best-effort and cannot guarantee removal of every secret.')
    put('NOTE: Large/binary/secret/backup/dependency files are omitted; omissions are recorded.')
    put('\n========== VERSION ==========' )
    for label,args in [('branch',['git','rev-parse','--abbrev-ref','HEAD']),('commit',['git','rev-parse','HEAD'])]:
        try:
            r=subprocess.run(args,cwd=str(project),capture_output=True,text=True,timeout=8)
            put(label+': '+(r.stdout.strip() if r.returncode==0 else 'unavailable'))
        except Exception as e: put(label+': unavailable ('+type(e).__name__+')')
    put('python: '+sys.version.replace('\n',' '))
    put('\n========== INVENTORY ==========' )
    count=0
    def walk_error(e): problems.append('walk: '+str(e))
    for root,dirs,names in os.walk(project, topdown=True, followlinks=False, onerror=walk_error):
        base=Path(root)
        for name in sorted(dirs):
            p=base/name
            if p.is_symlink() or name.lower() in SKIP_DIRS:
                excluded.append('directory omitted: '+str(p.relative_to(project)))
        dirs[:]=sorted(d for d in dirs if d.lower() not in SKIP_DIRS and not (base/d).is_symlink())
        for name in sorted(names):
            count+=1
            if count > MAX_ENTRIES:
                problems.append('inventory entry limit reached: '+str(MAX_ENTRIES)); dirs[:]=[]; break
            p=base/name
            try:
                rel=p.relative_to(project).as_posix()
                if p.is_symlink(): excluded.append('symlink omitted: '+rel); continue
                if not p.is_file(): continue
                st=p.stat(); total_size+=st.st_size
                put('FILE | '+rel+' | bytes='+str(st.st_size))
                if SECRET_NAME.search(name): excluded.append('sensitive filename: '+rel); continue
                with p.open('rb') as f: header=f.read(16)
                if header==b'SQLite format 3\x00': databases.append(p); continue
                control_json = p.suffix.lower()=='.json' and ('PROJECT_CONTROL/' in rel or rel.startswith('DB01_BASELINE/'))
                textlog = p.suffix.lower()=='.txt' and rel.startswith('PROJECT_CONTROL/')
                if p.suffix.lower() in TEXT_SUFFIXES or control_json or textlog:
                    files.append((p,rel,st.st_size))
            except Exception as e: problems.append(str(p)+': '+type(e).__name__+': '+str(e))
        if count>MAX_ENTRIES: break
    put('\n========== SOURCE AND PROJECT DOCUMENTS ==========')
    written=0; included=0
    # Most important handover and central code first if the byte limit is reached.
    def priority(x):
        rel=x[1]
        return (0 if rel.startswith(('PROJECT_CONTROL/','docs/','src/','database/schema/','tests/')) else 1,rel)
    for p,rel,size in sorted(files,key=priority):
        if size>MAX_TEXT_FILE:
            excluded.append('text file too large: '+rel+' ('+str(size)+' bytes)'); continue
        if written+size>MAX_TEXT_TOTAL:
            excluded.append('total text budget reached: '+rel); continue
        try:
            raw=p.read_bytes()
            if b'\x00' in raw:
                excluded.append('binary-like text file: '+rel); continue
            text=raw.decode('utf-8',errors='replace')
            put('\n--- BEGIN FILE: '+rel+' | bytes='+str(len(raw))+' | sha256='+hashlib.sha256(raw).hexdigest()+' ---')
            for number,line in enumerate(clean(text).splitlines(),1): put(str(number).zfill(6)+' | '+line)
            put('--- END FILE: '+rel+' ---')
            written+=len(raw); included+=1
        except Exception as e: problems.append('reading '+rel+': '+type(e).__name__+': '+str(e))
    put('\n========== SQLITE DATABASE INVENTORY ==========')
    if not databases: put('No SQLite files found in scanned paths. Backup folders are excluded.')
    for db in databases[:20]:
        rel=db.relative_to(project).as_posix()
        put('\n--- DATABASE '+rel+' ---')
        try:
            before=db_state(db)
            with tempfile.TemporaryDirectory(prefix='behzad_audit_') as temp:
                cp=Path(temp)/'copy.sqlite3'
                shutil.copyfile(db,cp)
                wal=Path(str(db)+'-wal')
                if wal.exists(): shutil.copyfile(wal,Path(str(cp)+'-wal'))
                after=db_state(db)
                put('source_copy_stable: '+str(before==after))
                if before!=after:
                    put('SKIPPED: database/WAL changed during copy; stop running project and retry.'); continue
                uri=cp.resolve().as_uri()+'?mode=ro'
                conn=sqlite3.connect(uri,uri=True,timeout=5)
                try:
                    conn.execute('PRAGMA query_only=ON')
                    for label,sql in [('quick_check','PRAGMA quick_check'),('foreign_key_check','PRAGMA foreign_key_check'),('user_version','PRAGMA user_version')]:
                        try:
                            rows=timed(conn,sql)
                            if label=='foreign_key_check': put(label+'_count: '+str(len(rows)))
                            else: put(label+': '+clean(repr(rows[:10])))
                        except Exception as e: put(label+' ERROR: '+str(e))
                    tables=timed(conn,"SELECT name, type FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name")
                    put('object_count: '+str(len(tables)))
                    for name,kind in tables[:500]:
                        put('\nOBJECT '+str(name)+' | '+str(kind))
                        try:
                            cols=timed(conn,'PRAGMA table_info('+q(name)+')')
                            put('columns: '+clean(repr(cols)))
                            put('foreign_keys: '+clean(repr(timed(conn,'PRAGMA foreign_key_list('+q(name)+')'))))
                            indexes=timed(conn,'PRAGMA index_list('+q(name)+')')
                            put('indexes: '+clean(repr(indexes)))
                            for idx in indexes[:100]:
                                put('index_columns '+str(idx[1])+': '+clean(repr(timed(conn,'PRAGMA index_info('+q(idx[1])+')'))))
                            if kind=='table': put('row_count: '+str(timed(conn,'SELECT COUNT(*) FROM '+q(name))[0][0]))
                        except Exception as e: put('object ERROR: '+str(e))
                    if len(tables)>500: excluded.append('database objects omitted after 500: '+rel)
                finally: conn.close()
        except Exception as e: problems.append('database '+rel+': '+type(e).__name__+': '+str(e)); put('DATABASE ERROR: '+str(e))
    if len(databases)>20: excluded.append('databases omitted after 20: '+str(len(databases)-20))
    put('\n========== EXCLUSIONS ==========')
    for x in excluded: put(clean(x))
    put('\n========== ERRORS / LIMITS ==========')
    for x in problems: put(clean(x))
    if not problems: put('None reported.')
    put('\n========== SUMMARY ==========')
    put('inventory_file_count: '+str(min(count,MAX_ENTRIES)))
    put('inventory_file_bytes: '+str(total_size))
    put('source_files_included: '+str(included))
    put('source_raw_bytes_included: '+str(written))
    put('sqlite_files_found: '+str(len(databases)))
    put('exclusions_count: '+str(len(excluded)))
    put('errors_count: '+str(len(problems)))
    put('END_OF_REPORT')
print('\nگزارش ساخته شد:')
print(output)
print('\nاین یک فایل متنی است؛ پس از بررسی اطلاعات خصوصی، آن را در همین گفتگو ارسال کنید.')
print('در صورت وجود خطا یا فایل حذف‌شده، جزئیات داخل خود گزارش ثبت شده است.')
PY
