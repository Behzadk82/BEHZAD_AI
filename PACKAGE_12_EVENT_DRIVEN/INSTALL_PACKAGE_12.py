from pathlib import Path
import shutil,json
ROOT=Path(__file__).resolve().parent; PROJECT=Path.cwd().resolve()
if not (PROJECT/'src'/'core'/'database.py').exists(): raise SystemExit('Run from BEHZAD_AI project root')
backup=PROJECT/'PROJECT_CONTROL'/'backups'/'pre_stage12_package_install';backup.mkdir(parents=True,exist_ok=True)
db=PROJECT/'database'/'behzad_ai.sqlite3'
if db.exists():shutil.copy2(db,backup/'behzad_ai.sqlite3')
for src in (ROOT/'payload').rglob('*'):
 if src.is_file():
  rel=src.relative_to(ROOT/'payload');dst=PROJECT/rel;dst.parent.mkdir(parents=True,exist_ok=True)
  if dst.exists() and rel.parts[0]=='src':shutil.copy2(dst,backup/(str(rel).replace('/','__')+'.bak'))
  shutil.copy2(src,dst)
from src.core.database import Database
database=Database(db);applied=database.initialize(PROJECT/'database'/'schema')
report={{'package':'12','backup':str(backup),'migrations_applied':applied,'database_health':database.health_check(),'operational_acceptance':'AWAITING_SOURCE','stage_status':'IN_PROGRESS'}}
p=PROJECT/'PROJECT_CONTROL'/'STAGE12_INSTALL_REPORT.json';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
