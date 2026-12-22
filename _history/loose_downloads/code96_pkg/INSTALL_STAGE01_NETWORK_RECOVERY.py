#!/usr/bin/env python3
from __future__ import annotations
import os, shutil
from datetime import datetime, timezone
from pathlib import Path

def main():
    package=Path(__file__).resolve().parent
    env=os.environ.get('BEHZAD_AI_PROJECT')
    candidates=[Path(env).expanduser() if env else None,Path.cwd(),Path.home()/'storage'/'downloads'/'BEHZAD_AI',Path('/storage/emulated/0/Download/BEHZAD_AI')]
    root=next((p.resolve() for p in candidates if p and (p/'src'/'data').is_dir() and (p/'database').is_dir()),None)
    if root is None: raise SystemExit('BEHZAD_AI project not found')
    src=package/'stage01_network_recovery_diagnostic.py'
    if not src.is_file(): raise SystemExit('Package diagnostic missing')
    target=root/'scripts'/'stage01_network_recovery_diagnostic.py'; target.parent.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'); backup=root/'database'/'backups'/f'pre_stage01_network_recovery_{stamp}'
    if target.exists(): backup.mkdir(parents=True,exist_ok=True); shutil.copy2(target,backup/target.name)
    shutil.copy2(src,target)
    print('STAGE01_NETWORK_RECOVERY_INSTALL: PASS'); print('PROJECT:',root); print('INSTALLED:',target); print('BACKUP:',backup if backup.exists() else 'none_new_file'); print('CENTRAL_DATABASE: unchanged; no migration')
    print('NEXT: python scripts/stage01_network_recovery_diagnostic.py')
if __name__=='__main__': main()
