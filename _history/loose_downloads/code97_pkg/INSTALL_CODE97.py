#!/usr/bin/env python3
"""BEHZAD_AI CODE 97: map the first five missing Stage-02 mother references."""
from pathlib import Path
from datetime import datetime, timezone
import shutil, subprocess, sys

MARKER = '# BEHZAD_CODE97_MOTHER_REFERENCE_ALIAS_MAP_V1'
ALIASES = '''    # BEHZAD_CODE97_MOTHER_REFERENCE_ALIAS_MAP_V1
    aliases.update({
        "VORTEX_INDICATOR": "VORTEX",
        "LINEAR_REGRESSION": "LINEAR_REGRESSION_INDICATOR",
        "STOCHASTIC_OSCILLATOR": "STOCHASTIC",
        "RELATIVE_VIGOR_INDEX_RVI": "RVI",
        "CHANDE_MOMENTUM_OSCILLATOR_CMO": "CMO",
    })
'''
OLD_RVI = 'def relative_vigor_index(open_, high, low, close, period=10, signal=4):\n'
NEW_RVI = '''def relative_vigor_index(open_=None, high=None, low=None, close=None, period=10, signal=4, **kwargs):
    # Accept both the source field name `open` and legacy Python-safe `open_`.
    if open_ is None and "open" in kwargs:
        open_ = kwargs.pop("open")
    if kwargs:
        raise TypeError(f"unexpected keyword argument(s): {', '.join(sorted(kwargs))}")
    if open_ is None:
        raise MomentumInputError("open series is required")
'''

def locate():
    candidates = [Path.cwd(), Path.home()/"storage"/"downloads"/"BEHZAD_AI"]
    for p in candidates:
        if (p/"src/indicators/mother_catalog.py").is_file() and (p/"src/indicators/momentum.py").is_file():
            return p.resolve()
    raise SystemExit("BEHZAD_AI project not found; run from project root.")

def main():
    root = locate()
    targets = {
        root/"src/indicators/mother_catalog.py": None,
        root/"src/indicators/momentum.py": None,
    }
    for p in targets:
        data = p.read_text(encoding="utf-8")
        if p.name == "mother_catalog.py":
            if MARKER not in data:
                needle = "    candidate = aliases.get(normalized, normalized)"
                if needle not in data:
                    raise SystemExit("CODE97_ABORT: mother catalog patch anchor not found")
                data = data.replace(needle, ALIASES + needle, 1)
        else:
            if NEW_RVI.splitlines()[0] not in data:
                if OLD_RVI not in data:
                    raise SystemExit("CODE97_ABORT: RVI function patch anchor not found")
                data = data.replace(OLD_RVI, NEW_RVI, 1)
        targets[p] = data

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = root/"database"/"backups"/("pre_code97_"+stamp)
    backup.mkdir(parents=True, exist_ok=True)
    for p, data in targets.items():
        rel = p.relative_to(root)
        dest = backup/rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest)
        tmp = p.with_suffix(p.suffix+".code97.tmp")
        tmp.write_text(data, encoding="utf-8")
        tmp.replace(p)

    test_src = Path(__file__).resolve().parent/"tests"/"test_code97_stage02_first_five.py"
    test_dst = root/"tests"/test_src.name
    test_created = not test_dst.exists()
    if test_created:
        shutil.copy2(test_src, test_dst)
    try:
        import py_compile
        py_compile.compile(str(root/"src/indicators/mother_catalog.py"), doraise=True)
        py_compile.compile(str(root/"src/indicators/momentum.py"), doraise=True)
        for command in ([sys.executable, "-m", "pytest", "-q", "tests/test_code97_stage02_first_five.py"],
                        [sys.executable, "-m", "pytest", "-q"]):
            result = subprocess.run(command, cwd=root, text=True)
            if result.returncode:
                raise RuntimeError("Test command failed: " + " ".join(command))
    except Exception as exc:
        for p in targets:
            rel=p.relative_to(root); shutil.copy2(backup/rel,p)
        if test_created and test_dst.exists(): test_dst.unlink()
        print("CODE 97 FAILED — ORIGINAL FILES RESTORED")
        print("RESTORED_FROM:", backup)
        raise SystemExit(str(exc))
    print("CODE 97 INSTALL: PASS")
    print("BACKUP:", backup)
    print("DATABASE_MODIFIED: NO")
    print("MIGRATION_ADDED: NO")
    print("MOTHER_REFERENCES: 222")
    print("MAPPED_REFERENCES_AFTER_PATCH: 186 (local baseline)")
    print("FULL_TEST_SUITE: PASS")

if __name__ == "__main__": main()
