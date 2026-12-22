#!/usr/bin/env python3
"""BEHZAD_AI CODE 98 — install first five Stage-02 indicator calculations."""
from pathlib import Path
from datetime import datetime, timezone
import shutil, subprocess, sys

MARKER = "# BEHZAD_CODE98_STAGE02_BATCH1_REGISTRY_V1"
REGISTRY_BLOCK = '''\n# BEHZAD_CODE98_STAGE02_BATCH1_REGISTRY_V1\nfrom . import stage02_batch1 as _stage02_batch1\nINDICATORS.update(_stage02_batch1.INDICATORS)\nFUNCTIONS.update(_stage02_batch1.FUNCTIONS)\n'''
ALIASES = '''        "VORTEX_INDICATOR": "VORTEX",\n        "LINEAR_REGRESSION": "LINEAR_REGRESSION_INDICATOR",\n        "STOCHASTIC_OSCILLATOR": "STOCHASTIC",\n        "RELATIVE_VIGOR_INDEX_RVI": "RVI",\n        "CHANDE_MOMENTUM_OSCILLATOR_CMO": "CMO",\n'''

def locate():
    candidates=[Path.cwd(),Path.home()/"storage"/"downloads"/"BEHZAD_AI"]
    for p in candidates:
        if (p/"src/indicators/registry.py").is_file() and (p/"database/backups").is_dir():
            return p.resolve()
    raise SystemExit("BEHZAD_AI project not found; run from project root.")

def main():
    root=locate()
    sys.path.insert(0, str(root))
    registry=root/"src/indicators/registry.py"
    mother=root/"src/indicators/mother_catalog.py"
    module=root/"src/indicators/stage02_batch1.py"
    payload=Path(__file__).resolve().parent/"stage02_batch1.py"
    tests_src=Path(__file__).resolve().parent/"tests/test_code98_stage02_batch1.py"
    if not payload.is_file() or not tests_src.is_file():
        raise SystemExit("CODE98 package payload is incomplete")
    rtext=registry.read_text(encoding="utf-8")
    mtext=mother.read_text(encoding="utf-8")
    if MARKER not in rtext:
        needle="FUNCTIONS.update(ADVANCED_FUNCTIONS)"
        if needle not in rtext: raise SystemExit("CODE98_ABORT: registry anchor missing")
        rtext=rtext.replace(needle,needle+REGISTRY_BLOCK,1)
    alias_marker='"VORTEX_INDICATOR": "VORTEX"'
    if alias_marker not in mtext:
        needle='        "CHande_Kroll_Stop": "CHANDE_KROLL_STOP",\n'
        if needle not in mtext: raise SystemExit("CODE98_ABORT: mother catalog alias anchor missing")
        mtext=mtext.replace(needle,needle+ALIASES,1)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup=root/"database/backups"/("pre_code98_"+stamp)
    backup.mkdir(parents=True,exist_ok=True)
    targets={registry:rtext,mother:mtext}
    for path in (registry,mother,module):
        if path.exists():
            dest=backup/path.relative_to(root); dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(path,dest)
    test_dst=root/"tests/test_code98_stage02_batch1.py"
    test_created=not test_dst.exists()
    try:
        module.write_text(payload.read_text(encoding="utf-8"),encoding="utf-8")
        registry.write_text(rtext,encoding="utf-8")
        mother.write_text(mtext,encoding="utf-8")
        if test_created: shutil.copy2(tests_src,test_dst)
        import py_compile
        for path in (module,registry,mother): py_compile.compile(str(path),doraise=True)
        for cmd in ([sys.executable,"-m","pytest","-q","tests/test_code98_stage02_batch1.py"],
                    [sys.executable,"-m","pytest","-q"]):
            result=subprocess.run(cmd,cwd=root,text=True)
            if result.returncode: raise RuntimeError("test failed: "+" ".join(cmd))
        from src.indicators import registry as reg
        from src.indicators.mother_catalog import build_mapped_catalog
        rows=build_mapped_catalog(reg.CATALOG); by_id={x["reference_id"]:x for x in rows}
        expected={"01.2.1.018":"VORTEX","01.2.1.022":"LINEAR_REGRESSION_INDICATOR",
                  "01.2.2.003":"STOCHASTIC","01.2.2.012":"RVI","01.2.2.013":"CMO"}
        for ref,key in expected.items():
            if by_id[ref]["implementation_key"]!=key or by_id[ref]["implementation_status"]!="implemented":
                raise RuntimeError("mother reference mapping failed: "+ref)
    except Exception as exc:
        for path in (registry,mother,module):
            saved=backup/path.relative_to(root)
            if saved.exists(): shutil.copy2(saved,path)
            elif path==module and path.exists(): path.unlink()
        if test_created and test_dst.exists(): test_dst.unlink()
        print("CODE 98 FAILED — ORIGINAL FILES RESTORED")
        print("RESTORED_FROM:",backup)
        raise SystemExit(str(exc))
    print("CODE 98 INSTALL: PASS")
    print("BACKUP:",backup)
    print("STAGE02_INDICATORS: VORTEX, LINEAR_REGRESSION, STOCHASTIC, RVI, CMO")
    print("MOTHER_REFERENCES: 5/5 MAPPED TO EXECUTABLE FUNCTIONS")
    print("DATABASE_MODIFIED: NO")
    print("MIGRATION_ADDED: NO")
    print("TRADING_SIGNALS: NONE")
    print("FULL_TEST_SUITE: PASS")

if __name__=="__main__": main()
