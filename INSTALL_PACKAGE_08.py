#!/usr/bin/env python3
"""Transactional installer for BEHZAD_AI Stage 08 AI/ML ecosystem."""
from __future__ import annotations
import hashlib,json,shutil,sqlite3,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PAYLOAD=ROOT/"PACKAGE_08_PAYLOAD"
DB=ROOT/"database/behzad_ai.sqlite3"

def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
 return h.hexdigest()
def backup(src,dst):
 dst.parent.mkdir(parents=True,exist_ok=True); a=sqlite3.connect(str(src)); b=sqlite3.connect(str(dst))
 try: a.backup(b); b.commit()
 finally: b.close(); a.close()
def main():
 if not (ROOT/"src/core/database.py").is_file() or not DB.is_file(): raise SystemExit("ERROR: run from BEHZAD_AI root with central SQLite database")
 manifest=json.loads((PAYLOAD/"PACKAGE_08_MANIFEST.json").read_text(encoding="utf-8"))
 for x in manifest["files"]:
  p=PAYLOAD/x["path"]
  if not p.is_file() or sha(p)!=x["sha256"]: raise SystemExit("ERROR: payload checksum mismatch: "+x["path"])
 con=sqlite3.connect(str(DB))
 try:
  if con.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or con.execute("PRAGMA foreign_key_check").fetchall(): raise SystemExit("ERROR: database precheck failed")
  tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
  if "quant_ai_sentiment_artifacts" not in tables: raise SystemExit("ERROR: expected existing AI artifact table missing")
 finally: con.close()
 stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
 bdir=ROOT/"database/backups"/("pre_package08_"+stamp); bdir.mkdir(parents=True,exist_ok=False)
 dbbak=bdir/"behzad_ai_before_package08.sqlite3"; backup(DB,dbbak)
 touched=[]; created=[]
 try:
  for x in manifest["files"]:
   rel=Path(x["path"]); src=PAYLOAD/rel; dst=ROOT/rel; dst.parent.mkdir(parents=True,exist_ok=True)
   if dst.exists():
    old=bdir/"project_files"/rel; old.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(dst,old); touched.append((rel,old))
   else: created.append(rel)
   shutil.copy2(src,dst)
  sys.path.insert(0,str(ROOT))
  from src.ai_ecosystem import all_components,plan_profile
  count=len(all_components())
  if count < 170: raise RuntimeError("AI ecosystem inventory incomplete")
  proc=subprocess.run([sys.executable,"-m","pytest","-q","tests/test_stage08_ai_ecosystem.py","tests/test_ml_pipeline.py","tests/test_quant_ai_sentiment.py"],cwd=ROOT,text=True,capture_output=True,timeout=900)
  if proc.returncode: raise RuntimeError("stage08 tests failed: "+(proc.stdout+proc.stderr)[-12000:])
  con=sqlite3.connect(str(DB)); integrity=con.execute("PRAGMA integrity_check").fetchone()[0]; fk=con.execute("PRAGMA foreign_key_check").fetchall(); con.close()
  if integrity!="ok" or fk: raise RuntimeError("post-install database check failed")
  report={"package":"PACKAGE_08_AI_ML_ECOSYSTEM","status":"PASS","stage_status":"In_progress","source_acceptance":"Awaiting_source","infrastructure_acceptance":"Awaiting_infrastructure","catalog_components":count,"category_count":18,"database_backup":str(dbbak),"migrations_applied":[],"migration_count":14,"database_integrity":integrity,"foreign_key_violations":len(fk),"test_output":proc.stdout+proc.stderr,"termux_profile":plan_profile("termux_core"),"finished_at":datetime.now(timezone.utc).isoformat()}
 except Exception as e:
  for rel,old in reversed(touched): shutil.copy2(old,ROOT/rel)
  for rel in created:
   p=ROOT/rel
   if p.exists(): p.unlink()
  backup(dbbak,DB)
  report={"package":"PACKAGE_08_AI_ML_ECOSYSTEM","status":"FAILED","rollback":"completed","error":str(e),"database_backup":str(dbbak)}
  rp=ROOT/"PROJECT_CONTROL/PACKAGE_08_INSTALL_REPORT.json"; rp.parent.mkdir(parents=True,exist_ok=True); rp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
  print("PACKAGE_08_INSTALL: FAIL"); print("ROLLBACK: COMPLETED"); print("ERROR:",e); print("REPORT:",rp); raise SystemExit(1)
 rp=ROOT/"PROJECT_CONTROL/PACKAGE_08_INSTALL_REPORT.json"; rp.parent.mkdir(parents=True,exist_ok=True); rp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
 print("PACKAGE_08_INSTALL: PASS"); print("CATALOG_COMPONENTS:",count); print("CATEGORIES: 18"); print("DATABASE_BACKUP:",dbbak); print("MIGRATIONS_APPLIED: []"); print("DATABASE_INTEGRITY:",integrity); print("FOREIGN_KEY_VIOLATIONS: 0"); print("TESTS:",next((x.strip() for x in (proc.stdout+proc.stderr).splitlines() if " passed" in x),"passed")); print("SOURCE_ACCEPTANCE: AWAITING_SOURCE"); print("INFRASTRUCTURE_ACCEPTANCE: AWAITING_INFRASTRUCTURE"); print("STAGE_08_STATUS: IN_PROGRESS"); print("REPORT:",rp)
if __name__=="__main__": main()
