from pathlib import Path
import sys, ast, time, sqlite3, importlib, subprocess

ROOT=Path.cwd()
REPORT=[]
PASS=WARN=FAIL=0

def log(status,name,detail=""):
    global PASS,WARN,FAIL
    if status=="PASS": PASS+=1
    elif status=="WARN": WARN+=1
    else: FAIL+=1
    line=f"[{status}] {name} | {detail}"
    REPORT.append(line)
    print(line)

print("BEHZAD_AI FULL AUDIT")
print("ROOT:",ROOT)
print("PYTHON:",sys.version)

# 1. Required files
print("\n===== 1. FILES =====")
for f in [
 "src/indicators/advanced.py",
 "src/indicators/volatility.py",
 "src/indicators/volume.py",
 "src/indicators/price_structure.py",
 "src/indicators/orderflow.py",
 "src/indicators/statistical.py",
 "src/indicators/cycles.py",
 "src/indicators/composite.py",
 "src/indicators/iran_market.py",
]:
    p=ROOT/f
    log("PASS" if p.is_file() else "FAIL",f,
        "exists" if p.is_file() else "missing")

# 2. Syntax
print("\n===== 2. PYTHON SYNTAX =====")
files=list((ROOT/"src").rglob("*.py"))
syntax_bad=[]
for p in files:
    try:
        ast.parse(p.read_text(encoding="utf-8"),filename=str(p))
    except Exception as e:
        syntax_bad.append((str(p),str(e)))
log("PASS" if not syntax_bad else "FAIL",
    "SYNTAX",f"{len(files)} files; {len(syntax_bad)} errors")
for p,e in syntax_bad:
    log("FAIL",p,e)

# 3. Imports and catalogs
print("\n===== 3. MODULE IMPORTS =====")
names=[
 "volatility","volume","price_structure","orderflow",
 "statistical","cycles","composite","iran_market","advanced"
]
mods={}
for name in names:
    try:
        mods[name]=importlib.import_module("src.indicators."+name)
        log("PASS","IMPORT "+name)
    except Exception as e:
        log("FAIL","IMPORT "+name,repr(e))

print("\n===== 4. CATALOGS =====")
expected={
 "volatility":15,
 "volume":19,
 "price_structure":20,
 "orderflow":20,
 "statistical":22,
 "cycles":12,
 "composite":20,
 "iran_market":28,
}
for name,count in expected.items():
    m=mods.get(name)
    if m is None:
        log("FAIL",name,"module unavailable")
        continue
    ind=getattr(m,"INDICATORS",None)
    fun=getattr(m,"FUNCTIONS",None)
    if not isinstance(ind,dict) or not isinstance(fun,dict):
        log("FAIL",name,"catalog dictionaries missing")
        continue
    missing=set(ind)-set(fun)
    extra=set(fun)-set(ind)
    status="PASS" if not missing and not extra and len(ind)==count else "WARN"
    log(status,name,
        f"indicators={len(ind)} expected={count} functions={len(fun)} missing={len(missing)} extra={len(extra)}")
    for k in sorted(missing):
        log("FAIL",name+" missing function",k)

# 5. Central registry
print("\n===== 5. CENTRAL REGISTRY =====")
m=mods.get("advanced")
if m:
    ind=getattr(m,"INDICATORS",{})
    fun=getattr(m,"FUNCTIONS",{})
    missing=set(ind)-set(fun)
    log("PASS" if not missing else "FAIL",
        "ADVANCED REGISTRY",
        f"indicators={len(ind)} functions={len(fun)} missing={len(missing)}")
    for k in sorted(missing):
        log("FAIL","CENTRAL MISSING",k)
else:
    log("FAIL","ADVANCED REGISTRY","module unavailable")

# 6. Database
print("\n===== 6. DATABASE =====")
candidates=[
 ROOT/"database/behzad_ai.sqlite3",
 ROOT/"behzad_ai.sqlite3",
 ROOT/"data/behzad_ai.sqlite3",
]
db=next((p for p in candidates if p.is_file()),None)
if db:
    try:
        con=sqlite3.connect("file:"+str(db)+"?mode=ro",uri=True)
        result=con.execute("PRAGMA integrity_check").fetchone()[0]
        log("PASS" if result=="ok" else "FAIL","DATABASE INTEGRITY",result)
        tables=con.execute(
          "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        log("PASS","DATABASE TABLES",str(len(tables)))
        con.close()
    except Exception as e:
        log("FAIL","DATABASE",repr(e))
else:
    log("WARN","DATABASE","not found in standard paths")

# 7. Migrations
print("\n===== 7. MIGRATIONS =====")
migration_dirs=[ROOT/"migrations",ROOT/"database/migrations"]
md=next((p for p in migration_dirs if p.is_dir()),None)
if md:
    migrations=sorted(md.glob("*.sql"))
    log("PASS","MIGRATIONS",f"{len(migrations)} SQL files")
    for p in migrations:
        log("PASS","MIGRATION FILE",p.name)
else:
    log("WARN","MIGRATIONS","directory not found")

# 8. Existing test suite
print("\n===== 8. PROJECT TESTS =====")
td=ROOT/"tests"
if td.is_dir():
    try:
        if importlib.util.find_spec("pytest"):
            cmd=[sys.executable,"-m","pytest","-q","tests"]
        else:
            cmd=[sys.executable,"-m","unittest","discover","-s","tests"]
        r=subprocess.run(cmd,cwd=ROOT,text=True,
                         stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT,timeout=600)
        print(r.stdout[-10000:])
        log("PASS" if r.returncode==0 else "FAIL",
            "TEST SUITE","exit="+str(r.returncode))
    except Exception as e:
        log("WARN","TEST SUITE",repr(e))
else:
    log("WARN","TEST SUITE","tests directory missing")

# 9. Summary
print("\n===== FINAL SUMMARY =====")
print("PASS:",PASS)
print("WARN:",WARN)
print("FAIL:",FAIL)

REPORT.extend([
 "",
 "FINAL SUMMARY",
 "PASS: "+str(PASS),
 "WARN: "+str(WARN),
 "FAIL: "+str(FAIL),
])
out=ROOT/"BEHZAD_AI_FULL_AUDIT.txt"
out.write_text("\n".join(REPORT),encoding="utf-8")
print("REPORT CREATED:",out)
