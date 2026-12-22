#!/usr/bin/env python3
from pathlib import Path
from datetime import datetime
import os, shutil, sys, zipfile

def locate():
    env=os.environ.get('BEHZAD_AI_PROJECT')
    if env and (Path(env).expanduser()/'database').is_dir(): return Path(env).expanduser().resolve()
    for p in (Path.cwd(),*Path.cwd().parents):
        if (p/'database').is_dir() and (p/'src').is_dir(): return p
    p=Path.home()/'storage'/'downloads'/'BEHZAD_AI'
    if (p/'database').is_dir(): return p
    raise RuntimeError('Project not found; set BEHZAD_AI_PROJECT')
root=locate(); here=Path(__file__).resolve().parent
src=here/'stage01_live_source_diagnostic.py'
if not src.is_file(): raise SystemExit('PACKAGE_ERROR: diagnostic script missing')
target=root/'scripts'/'stage01_live_source_diagnostic.py'; target.parent.mkdir(parents=True,exist_ok=True)
backup=root/'database'/'backups'; backup.mkdir(parents=True,exist_ok=True)
if target.exists():
    stamp=datetime.now().strftime('%Y%m%dT%H%M%S')
    saved=backup/f'pre_stage01_live_diag_{stamp}.py'; shutil.copy2(target,saved); print('BACKUP:',saved)
shutil.copy2(src,target)
print('STAGE01_LIVE_DIAGNOSTIC_INSTALL: PASS')
print('INSTALLED:',target)
print('DATABASE: unchanged; no migration')
print('NEXT: python',target)
