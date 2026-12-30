#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BEHZAD_AI - Full Local Project Audit (read-only)
Run:
  python BEHZAD_AI_FULL_LOCAL_AUDIT.py /storage/emulated/0/Download/BEHZAD_AI
Optional:
  python BEHZAD_AI_FULL_LOCAL_AUDIT.py /path/to/BEHZAD_AI --run-pytest
  python BEHZAD_AI_FULL_LOCAL_AUDIT.py /path/to/BEHZAD_AI --skip-db-counts
The only project write is the audit output folder under PROJECT_CONTROL/FULL_LOCAL_AUDIT.
SQLite files are opened read-only. No schema/data changes are made.
"""
import argparse, csv, datetime as dt, hashlib, json, os, re, shutil, sqlite3, subprocess, sys, time, zipfile
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", ".venv_stage08_termux", "__pycache__", ".pytest_cache",
             "node_modules", ".mypy_cache", ".ruff_cache", "site-packages", "dist", "build"}
TEXT_EXT = {".py",".md",".txt",".json",".yaml",".yml",".toml",".ini",".cfg",".sql",".sh",".csv"}
PHASES = {
1:"Data Infrastructure",2:"Technical Indicators",3:"Technical Analysis",4:"Fundamental Analysis",
5:"Valuation",6:"Macroeconomics",7:"Quantitative Time Series",8:"AI / Machine Learning",
9:"News and Sentiment",10:"Market Microstructure",11:"Industry Analysis",12:"Event-Driven Analysis",
13:"Risk Management",14:"Portfolio Optimization",15:"Derivatives Analytics",16:"Behavioral Finance",
17:"Backtesting",18:"Analyst Competency",19:"Reporting and Documentation"}
TERMS = {
1:["data infrastructure","market data","tsetmc","codal","instrument identity","market_watch","ingestion"],
2:["indicator","vortex","stochastic","rvi","cmo","elder ray","keltner","donchian"],
3:["technical analysis","elliott","harmonic","gann","pitchfork","support","resistance"],
4:["fundamental","financial statement","codal","balance sheet","income statement","cash flow"],
5:["valuation","dcf","relative valuation","intrinsic value","fair value"],
6:["macro","inflation","interest rate","exchange rate","economic"],
7:["arima","garch","var model","time series","quantitative"],
8:["machine learning","xgboost","lightgbm","catboost","transformer","lstm","shap","lime"],
9:["sentiment","news","nlp","social media","news source"],
10:["microstructure","order book","orderbook","dom","footprint","time and sales","twap","tick"],
11:["industry analysis","industry","sector analysis","peer group"],
12:["event driven","corporate event","capital increase","dividend","codal event"],
13:["risk management","portfolio risk","var","cvar","drawdown"],
14:["portfolio optimization","portfolio manager","asset allocation"],
15:["derivatives","options","futures","implied volatility","open interest"],
16:["behavioral finance","prospect theory","behavioral"],
17:["backtesting","backtest","walk forward","out of sample","transaction cost"],
18:["analyst competency","competency","analyst skill"],
19:["reporting","dashboard","report generation","documentation"]
}
def sha256_file(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def safe_read(p, limit=2_000_000):
    try:
        if p.stat().st_size > limit: return ""
        return p.read_text(encoding="utf-8",errors="replace")
    except Exception: return ""
def rel(p, root):
    try:return str(p.relative_to(root))
    except:return str(p)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("project", nargs="?", default="/storage/emulated/0/Download/BEHZAD_AI")
    ap.add_argument("--run-pytest", action="store_true", help="Run pytest after collecting environment details")
    ap.add_argument("--skip-db-counts", action="store_true", help="Skip COUNT(*) for large SQLite tables")
    args=ap.parse_args()
    root=Path(args.project).expanduser().resolve()
    if not root.is_dir():
        print("ERROR: Project directory not found:",root); return 2
    stamp=dt.datetime.now().strftime("%Y%m%dT%H%M%S")
    out=root/"PROJECT_CONTROL"/"FULL_LOCAL_AUDIT"/("AUDIT_"+stamp)
    out.mkdir(parents=True,exist_ok=True)
    started=time.time()
    files=[]; dirs=[]; errors=[]; texts=[]; zip_reports=[]; db_reports=[]
    skip_names=set(SKIP_DIRS)
    for base, ds, fs in os.walk(root):
        bp=Path(base)
        ds[:] = [d for d in ds if d not in skip_names and not d.startswith(".") or d in {".env.example"}]
        dirs.append(rel(bp,root))
        for fn in fs:
            fp=bp/fn
            if out in fp.parents: continue
            try:
                st=fp.stat()
                rec={"path":rel(fp,root),"size_bytes":st.st_size,
                     "modified":dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                     "suffix":fp.suffix.lower()}
                files.append(rec)
                if fp.suffix.lower() in TEXT_EXT and st.st_size <= 2_000_000:
                    txt=safe_read(fp)
                    if txt: texts.append((fp,txt))
                if fp.suffix.lower()==".zip":
                    try:
                        with zipfile.ZipFile(fp) as z:
                            names=z.namelist()
                            bad=z.testzip()
                            top={}
                            for n in names:
                                part=n.split("/")[0] if n else ""
                                top[part]=top.get(part,0)+1
                            zip_reports.append({"path":rel(fp,root),"valid":bad is None,"bad_member":bad,
                                "entries":len(names),"compressed_bytes":st.st_size,
                                "top_level_entries":top,"sample":names[:80]})
                    except Exception as e: zip_reports.append({"path":rel(fp,root),"valid":False,"error":str(e)})
            except Exception as e: errors.append({"path":rel(fp,root),"error":str(e)})
    # Phase evidence: path/file/test/package/doc indicators, not a completion assertion.
    phase_rows=[]
    allpaths=[x["path"].lower() for x in files]
    alltext="\n".join(t.lower() for _,t in texts)
    for n,name in PHASES.items():
        needles=TERMS[n]
        matched_paths=[x for x in allpaths if any(k.replace(" ","_") in x or k in x for k in needles)]
        matched_tests=[x for x in matched_paths if "/test" in x or x.startswith("tests/") or "/tests/" in x]
        matched_pkgs=[x for x in matched_paths if "package_"+f"{n:02d}" in x or f"stage{n:02d}" in x or f"stage_{n:02d}" in x]
        matched_docs=[x for x in matched_paths if x.startswith("docs/") or "project_control/" in x]
        text_hits=sum(1 for k in needles if k in alltext)
        phase_rows.append({"stage":n,"name":name,"matching_files":len(matched_paths),
            "matching_test_files":len(matched_tests),"matching_package_or_stage_files":len(matched_pkgs),
            "matching_docs_or_control_files":len(matched_docs),"keyword_hits_in_text_files":text_hits,
            "evidence_paths_sample":matched_paths[:35],
            "audit_status":"NEEDS_EVIDENCE_REVIEW"})
    # SQLite read-only inspection
    db_paths=[root/x["path"] for x in files if x["suffix"] in {".db",".sqlite",".sqlite3"}]
    for db in db_paths:
        dr={"path":rel(db,root),"size_bytes":db.stat().st_size,"opened_read_only":False,"tables":[],"errors":[]}
        try:
            uri=db.as_uri()+"?mode=ro"
            con=sqlite3.connect(uri,uri=True,timeout=10)
            con.execute("PRAGMA query_only=ON")
            dr["opened_read_only"]=True
            for pragma in ["user_version","application_id","page_count","page_size","freelist_count","journal_mode"]:
                try: dr[pragma]=con.execute("PRAGMA "+pragma).fetchone()[0]
                except Exception as e: dr["errors"].append({"pragma":pragma,"error":str(e)})
            try: dr["integrity_check"]=con.execute("PRAGMA integrity_check").fetchmany(20)
            except Exception as e: dr["errors"].append({"pragma":"integrity_check","error":str(e)})
            try: dr["foreign_key_check"]=con.execute("PRAGMA foreign_key_check").fetchmany(100)
            except Exception as e: dr["errors"].append({"pragma":"foreign_key_check","error":str(e)})
            objects=con.execute("SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
            for typ,name,sql in objects:
                if typ!="table": continue
                tr={"table":name,"create_sql":sql,"columns":[],"foreign_keys":[],"indexes":[],"row_count":None}
                try:
                    tr["columns"]=[dict(cid=r[0],name=r[1],type=r[2],notnull=bool(r[3]),default=r[4],pk=r[5])
                                   for r in con.execute(f'PRAGMA table_info("{name.replace(chr(34),chr(34)*2)}")')]
                    tr["foreign_keys"]=[list(r) for r in con.execute(f'PRAGMA foreign_key_list("{name.replace(chr(34),chr(34)*2)}")')]
                    ix=con.execute(f'PRAGMA index_list("{name.replace(chr(34),chr(34)*2)}")').fetchall()
                    for ir in ix:
                        iname=ir[1]
                        tr["indexes"].append({"name":iname,"unique":bool(ir[2]),"origin":ir[3] if len(ir)>3 else None,
                            "columns":[list(q) for q in con.execute(f'PRAGMA index_info("{iname.replace(chr(34),chr(34)*2)}")')]})
                    if not args.skip_db_counts:
                        tr["row_count"]=con.execute(f'SELECT COUNT(*) FROM "{name.replace(chr(34),chr(34)*2)}"').fetchone()[0]
                except Exception as e: tr.setdefault("errors",[]).append(str(e))
                dr["tables"].append(tr)
            dr["object_counts"]={}
            for typ,name,sql in objects: dr["object_counts"][typ]=dr["object_counts"].get(typ,0)+1
            con.close()
        except Exception as e: dr["errors"].append({"open":str(e)})
        db_reports.append(dr)
    # key project files
    expected=["main.py","config.py","requirements.txt","README.md","src/core/config.py","src/core/database.py",
      "src/core/orchestrator.py","docs/ROADMAP.md","docs/DATABASE_DESIGN.md","docs/PROJECT_STATUS.md",
      "docs/CHANGELOG.md","docs/HANDOVER.md","PROJECT_CONTROL/MASTER_TASK_LIST.md",
      "PROJECT_CONTROL/PHASE_STATUS.md","PROJECT_CONTROL/DECISIONS.md"]
    expected_report={x:{"exists":(root/x).exists(),"size":(root/x).stat().st_size if (root/x).is_file() else None} for x in expected}
    # project-wide signals
    tests=[x for x in files if (x["path"].lower().startswith("tests/") or "/tests/" in x["path"].lower()) and x["suffix"]==".py"]
    packages=[x for x in files if re.search(r"package[_-]?(0[1-9]|1[0-9])",x["path"].lower())]
    reports=[x for x in files if any(k in x["path"].lower() for k in ["report","audit","status","manifest"])]
    top={}
    for x in files:
        first=x["path"].split("/")[0]; top[first]=top.get(first,0)+1
    # run pytest only if requested
    pytest_result=None
    if args.run_pytest:
        cmd=[sys.executable,"-m","pytest","-q"]
        try:
            proc=subprocess.run(cmd,cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=1800)
            pytest_result={"command":" ".join(cmd),"returncode":proc.returncode,"output":proc.stdout[-50000:]}
        except Exception as e: pytest_result={"error":str(e)}
    summary={
      "project":str(root),"audit_timestamp":dt.datetime.now().isoformat(timespec="seconds"),
      "audit_mode":"READ_ONLY_EXCEPT_AUDIT_OUTPUT","duration_seconds":round(time.time()-started,2),
      "file_count":len(files),"directory_count":len(dirs),"total_file_bytes":sum(x["size_bytes"] for x in files),
      "top_level_file_counts":top,"expected_core_files":expected_report,
      "python_test_file_count":len(tests),"package_related_file_count":len(packages),
      "report_status_manifest_file_count":len(reports),"sqlite_file_count":len(db_paths),
      "phase_evidence":phase_rows,"pytest":pytest_result,
      "limitations":["Presence of code/tests/packages is not proof of operational completion.",
       "This audit does not fetch external market data or verify provider credentials.",
       "SQLite inspection is read-only; row counts can be skipped with --skip-db-counts.",
       "Phase labels require review against the master roadmap and execution reports.",
       "The audit does not alter source files or database contents."]}
    # write outputs
    (out/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"sqlite_full_inspection.json").write_text(json.dumps(db_reports,ensure_ascii=False,indent=2,default=str),encoding="utf-8")
    (out/"zip_package_inspection.json").write_text(json.dumps(zip_reports,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"audit_errors.json").write_text(json.dumps(errors,ensure_ascii=False,indent=2),encoding="utf-8")
    with (out/"file_inventory.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=["path","size_bytes","modified","suffix"]); w.writeheader(); w.writerows(files)
    with (out/"phase_evidence.csv").open("w",newline="",encoding="utf-8-sig") as f:
        fields=["stage","name","matching_files","matching_test_files","matching_package_or_stage_files","matching_docs_or_control_files","keyword_hits_in_text_files","audit_status"]
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for x in phase_rows:w.writerow({k:x[k] for k in fields})
    with (out/"REPORT_FA.md").open("w",encoding="utf-8") as f:
        f.write("# گزارش ممیزی کامل محلی BEHZAD_AI\n\n")
        f.write(f"- زمان: {summary['audit_timestamp']}\n- مسیر: `{root}`\n- فایل‌ها: {len(files):,}\n- پوشه‌ها: {len(dirs):,}\n- حجم فایل‌ها: {summary['total_file_bytes']:,} bytes\n")
        f.write(f"- فایل تست پایتون: {len(tests)}\n- فایل مرتبط با بسته‌ها: {len(packages)}\n- فایل SQLite: {len(db_paths)}\n\n")
        f.write("## فایل‌های هسته و سند کنترل\n\n")
        for k,v in expected_report.items(): f.write(f"- {'[x]' if v['exists'] else '[ ]'} `{k}`"+(f" ({v['size']} bytes)" if v['size'] is not None else "")+"\n")
        f.write("\n## شواهد ساختاری ۱۹ مرحله (به معنی PASS نیست)\n\n")
        f.write("|مرحله|عنوان|فایل مرتبط|فایل تست|فایل بسته/مرحله|مستندات/کنترل|نتیجه ممیزی|\n|---:|---|---:|---:|---:|---:|---|\n")
        for x in phase_rows:
            f.write(f"|{x['stage']}|{x['name']}|{x['matching_files']}|{x['matching_test_files']}|{x['matching_package_or_stage_files']}|{x['matching_docs_or_control_files']}|نیازمند شواهد اجرایی|\n")
        f.write("\n## دیتابیس‌ها\n\n")
        for d in db_reports:
            f.write(f"- `{d['path']}`: {len(d['tables'])} جدول؛ بازشدن فقط‌خواندنی: {d['opened_read_only']}; integrity: `{d.get('integrity_check','نامشخص')}`\n")
            for t in d["tables"]:
                f.write(f"  - `{t['table']}`: rows={t['row_count']}, columns={len(t['columns'])}, indexes={len(t['indexes'])}, foreign_keys={len(t['foreign_keys'])}\n")
        f.write("\n## بسته‌های ZIP\n\n")
        for z in zip_reports:f.write(f"- `{z['path']}`: valid={z.get('valid')}, entries={z.get('entries')}, bad_member={z.get('bad_member')}\n")
        if pytest_result:
            f.write("\n## اجرای pytest\n\n")
            f.write(f"- return code: {pytest_result.get('returncode','نامشخص')}\n```text\n{pytest_result.get('output',pytest_result.get('error',''))}\n```\n")
        f.write("\n## محدودیت‌ها\n\n")
        for x in summary["limitations"]:f.write(f"- {x}\n")
    # create zip excluding itself
    zpath=out/"BEHZAD_AI_FULL_LOCAL_AUDIT.zip"
    with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED) as z:
        for fp in out.iterdir():
            if fp.is_file() and fp!=zpath:z.write(fp,fp.name)
    print("AUDIT_COMPLETED")
    print("PROJECT:",root)
    print("OUTPUT:",out)
    print("REPORT:",out/"REPORT_FA.md")
    print("ZIP:",zpath)
    print("FILES:",len(files),"DIRS:",len(dirs),"SQLITE:",len(db_paths),"TEST_FILES:",len(tests))
    print("PYTEST:", "NOT_RUN" if not args.run_pytest else (pytest_result or {}).get("returncode","ERROR"))
    return 0
if __name__=="__main__": sys.exit(main())
