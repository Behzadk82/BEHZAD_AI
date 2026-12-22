#!/usr/bin/env python3
from __future__ import annotations
import argparse, hashlib, json, os, platform, shutil, sqlite3, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def find_root():
    candidates = [Path.cwd(), Path.home()/"storage/downloads/BEHZAD_AI", Path("/storage/emulated/0/Download/BEHZAD_AI")]
    for p in candidates:
        if (p/"src").is_dir() and (p/"database").is_dir() and (p/"database/behzad_ai.sqlite3").is_file():
            return p.resolve()
    return None

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--profile",choices=["termux","linux-cpu","linux-gpu","audit"],default="termux")
    ap.add_argument("--install",action="store_true",help="attempt profile dependencies")
    ap.add_argument("--no-tests",action="store_true")
    args=ap.parse_args()
    root=find_root()
    if not root: raise SystemExit("ERROR: BEHZAD_AI root/central SQLite database not found; no changes made.")
    payload=Path(__file__).resolve().parent/"PACKAGE_08_PAYLOAD"
    inv_path=payload/"src/ai_ecosystem/catalog.json"
    inv=json.loads(inv_path.read_text(encoding="utf-8"))
    if len(inv.get("entries",[])) != 211: raise SystemExit("ERROR: expected 211 catalog entries.")
    db=root/"database/behzad_ai.sqlite3"
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir=root/"database/backups"/("pre_package08_completion_"+stamp)
    backup_dir.mkdir(parents=True,exist_ok=False)
    backup=backup_dir/"behzad_ai.sqlite3"
    shutil.copy2(db,backup)
    print("DATABASE_BACKUP:",backup)
    # Copy only Stage 08-owned paths; preserve all other project files.
    for rel in ["src/ai_ecosystem","docs/PHASE08_AI_ML_ECOSYSTEM_CATALOG.md","PROJECT_CONTROL/PHASE08_STATUS.md","PROJECT_CONTROL/SESSION_LOG/PHASE08.md","requirements"]:
        src=payload/rel
        if not src.exists(): continue
        dst=root/rel
        if src.is_dir():
            dst.mkdir(parents=True,exist_ok=True)
            for f in src.rglob("*"):
                if f.is_file():
                    target=dst/f.relative_to(src); target.parent.mkdir(parents=True,exist_ok=True)
                    if target.exists():
                        old=target.with_name(target.name+".pre_package08_completion_"+stamp)
                        shutil.copy2(target,old)
                    shutil.copy2(f,target)
        else:
            dst.parent.mkdir(parents=True,exist_ok=True)
            if dst.exists(): shutil.copy2(dst,dst.with_name(dst.name+".pre_package08_completion_"+stamp))
            shutil.copy2(src,dst)
    report={
      "package":"BEHZAD_AI_PACKAGE_08_COMPLETION","stage":8,"profile":args.profile,
      "timestamp_utc":datetime.now(timezone.utc).isoformat(),"platform":platform.platform(),
      "catalog_components":len(inv["entries"]),"categories":len(inv["categories"]),
      "database_backup":str(backup),"database_integrity":None,
      "component_results":[],"profile_install_attempted":False,
      "source_acceptance":"AWAITING_SOURCE","infrastructure_acceptance":"AWAITING_INFRASTRUCTURE"
    }
    # Keep one evidence row for every component. No component is marked installed by catalog presence.
    for e in inv["entries"]:
        report["component_results"].append({
          "id":e["id"],"name":e["name"],"category":e["category"],
          "component_type":e["component_type"],"install_method":e.get("install_method"),
          "pip_distribution":e.get("pip_distribution") or None,
          "termux_status":e["termux_status"],"installation_state":"NOT_VERIFIED",
          "import_or_binary_check":"NOT_RUN","smoke_test":"NOT_RUN","integration_check":"NOT_RUN"
        })
    if args.install and args.profile in ("termux","linux-cpu","linux-gpu"):
        req = payload/"requirements"/({
          "termux":"requirements-ml-termux-core.txt",
          "linux-cpu":"requirements-ml-linux-cpu-full.txt",
          "linux-gpu":"requirements-ml-linux-gpu-full.txt"
        }[args.profile])
        report["profile_install_attempted"]=True
        packages=[x.strip() for x in req.read_text().splitlines() if x.strip() and not x.startswith("#")]
        for pkg in packages:
            proc=subprocess.run([sys.executable,"-m","pip","install",pkg],capture_output=True,text=True)
            report.setdefault("package_install_log",[]).append({
              "distribution":pkg,"returncode":proc.returncode,
              "stdout_tail":proc.stdout[-1200:],"stderr_tail":proc.stderr[-1200:]
            })
        # map installed distributions to component IDs (package may serve more than one ref)
        ok={x["distribution"].lower() for x in report.get("package_install_log",[]) if x["returncode"]==0}
        for row in report["component_results"]:
            if row["pip_distribution"] and row["pip_distribution"].lower() in ok:
                row["installation_state"]="PIP_INSTALL_COMMAND_SUCCEEDED_IMPORT_PENDING"
    # DB health and integrity; no schema migration.
    con=sqlite3.connect(str(db))
    try:
        report["database_integrity"]=con.execute("PRAGMA integrity_check").fetchone()[0]
        report["foreign_key_violations"]=len(con.execute("PRAGMA foreign_key_check").fetchall())
    finally: con.close()
    if not args.no_tests:
        env=os.environ.copy(); env["PYTHONPATH"]=str(root)
        test=subprocess.run([sys.executable,"-m","pytest","-q",str(root/"tests")],cwd=root,env=env,capture_output=True,text=True)
        report["project_test_returncode"]=test.returncode
        report["project_test_output"]=(test.stdout+"\n"+test.stderr)[-12000:]
    # Stage-08 specific inventory smoke test using stdlib only.
    env=os.environ.copy(); env["PYTHONPATH"]=str(root)
    probe=subprocess.run([sys.executable,"-c",
      "from src.ai_ecosystem.installation import load_inventory,summarize; x=load_inventory(); s=summarize(x); assert s['components']==211 and s['categories']==18; print(s)"],
      cwd=root,env=env,capture_output=True,text=True)
    report["inventory_probe_returncode"]=probe.returncode
    report["inventory_probe_output"]=probe.stdout+probe.stderr
    report["sha256_catalog"]=sha(root/"src/ai_ecosystem/catalog.json")
    report["completion_rule"]="Stage 08 cannot be marked complete until each component has environment-appropriate install/import/smoke/integration evidence; external source and infrastructure gates remain separate."
    report_path=root/"PROJECT_CONTROL"/"PACKAGE_08_COMPLETION_REPORT.json"
    report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("CATALOG_COMPONENTS:",len(inv["entries"]))
    print("CATEGORIES:",len(inv["categories"]))
    print("INVENTORY_PROBE:", "PASS" if probe.returncode==0 else "FAIL")
    print("DATABASE_INTEGRITY:",report["database_integrity"])
    print("FOREIGN_KEY_VIOLATIONS:",report["foreign_key_violations"])
    if "project_test_returncode" in report: print("PROJECT_TESTS:", "PASS" if report["project_test_returncode"]==0 else "FAIL")
    print("REPORT:",report_path)
    print("STAGE_08_STATUS: IN_PROGRESS")
    if probe.returncode or report["database_integrity"]!="ok" or report["foreign_key_violations"]:
        raise SystemExit(1)
    if report.get("project_test_returncode",0): raise SystemExit(1)
if __name__=="__main__": main()
