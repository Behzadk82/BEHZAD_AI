from pathlib import Path
import shutil, sys
root=Path.cwd().resolve()
if not (root/'src'/'indicators'/'registry.py').is_file():
    raise RuntimeError('Run installer from the BEHZAD_AI project root')
source=Path(__file__).with_name('stage02_reconciliation_audit_code106.py')
target=root/'scripts'/'stage02_reconciliation_audit_code106.py'
if not source.is_file(): raise FileNotFoundError(source)
if target.exists(): raise RuntimeError(f'{target.name} already exists; refusing overwrite')
target.parent.mkdir(parents=True,exist_ok=True)
shutil.copy2(source,target)
try:
    compile(target.read_text(encoding='utf-8'),str(target),'exec')
except Exception:
    target.unlink(missing_ok=True); raise
print('CODE 106 INSTALL: PASS')
print(f'INSTALLED: {target}')
print('DATABASE_MODIFIED: NO')
print('MIGRATION_ADDED: NO')
print('NEXT: python scripts/stage02_reconciliation_audit_code106.py')
