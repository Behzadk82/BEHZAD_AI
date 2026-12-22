#!/usr/bin/env python3
from __future__ import annotations
import json, os, shutil, sys, zipfile
from datetime import datetime, timezone
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
SCRIPT_NAME = 'stage01_live_source_diagnostic_v2.py'
TEMPLATE_NAME = 'stage01_rss_feeds.json'

def find_project() -> Path:
    candidates = []
    env = os.environ.get('BEHZAD_AI_PROJECT')
    if env: candidates.append(Path(env).expanduser())
    here = Path.cwd()
    candidates.extend([here, Path.home()/'storage'/'downloads'/'BEHZAD_AI', Path('/storage/emulated/0/Download/BEHZAD_AI')])
    for p in candidates:
        p = p.resolve()
        if (p/'src'/'data'/'providers.py').is_file() and (p/'database').is_dir():
            return p
    raise SystemExit('BEHZAD_AI project not found. Set BEHZAD_AI_PROJECT to the project directory.')

def main():
    root = find_project()
    script_src = PACKAGE / SCRIPT_NAME
    if not script_src.is_file(): raise SystemExit('Package error: diagnostic script missing')
    target_dir = root/'scripts'; target_dir.mkdir(parents=True, exist_ok=True)
    config_dir = root/'config'; config_dir.mkdir(parents=True, exist_ok=True)
    target_script = target_dir/SCRIPT_NAME
    target_template = config_dir/TEMPLATE_NAME
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup_dir = root/'database'/'backups'/f'pre_stage01_live_diag_v2_{stamp}'
    changed = []
    for target in (target_script, target_template):
        if target.exists():
            backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup_dir/target.name)
    shutil.copy2(script_src, target_script); changed.append(str(target_script))
    if not target_template.exists():
        template = {'feeds': [], 'instructions': 'Add only operator-verified RSS/Atom HTTPS or HTTP URLs. Keep publisher, category, and URL evidence in notes. No feed is enabled automatically.'}
        target_template.write_text(json.dumps(template, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        changed.append(str(target_template))
    print('STAGE01_LIVE_DIAGNOSTIC_V2_INSTALL: PASS')
    print('PROJECT:', root)
    print('INSTALLED:', ','.join(changed))
    print('BACKUP:', backup_dir if backup_dir.exists() else 'none_new_files_only')
    print('CENTRAL_DATABASE: unchanged; no migration; no source registration')
    print('NEXT: python scripts/'+SCRIPT_NAME)
    return 0

if __name__ == '__main__': raise SystemExit(main())
