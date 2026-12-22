#!/usr/bin/env python3
"""BEHZAD_AI CODE 100: integrate five Stage-02 indicator references."""
from __future__ import annotations
import ast, shutil, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

MARKER = "# BEHZAD_CODE100_STAGE02_BATCH3_REGISTRY_V1"
ALIAS_MARKER = "# BEHZAD_CODE100_STAGE02_BATCH3_ALIASES_V1"
REGISTRY_BLOCK = '''\n# BEHZAD_CODE100_STAGE02_BATCH3_REGISTRY_V1\nfrom . import volume as _stage02_volume\nfrom . import price_structure as _stage02_price_structure\nINDICATORS.update(_stage02_volume.INDICATORS)\nFUNCTIONS.update(_stage02_volume.FUNCTIONS)\nINDICATORS.update(_stage02_price_structure.INDICATORS)\nFUNCTIONS.update(_stage02_price_structure.FUNCTIONS)\n'''
ALIASES = {
    "NEGATIVE_VOLUME_INDEX": "NVI",
    "POSITIVE_VOLUME_INDEX": "PVI",
    "VOLUME_RATE_OF_CHANGE": "VOLUME_ROC",
    "SUPPORT_AND_RESISTANCE_ZONES": "SUPPORT_RESISTANCE_ZONES",
    "MARKET_STRUCTURE_HIGH_LOW": "MARKET_STRUCTURE",
}
EXPECTED = {
    "Negative Volume Index": "NVI",
    "Positive Volume Index": "PVI",
    "Volume Rate of Change": "VOLUME_ROC",
    "Support and Resistance Zones": "SUPPORT_RESISTANCE_ZONES",
    "Market Structure High/Low": "MARKET_STRUCTURE",
}

def main():
    root = Path.cwd().resolve()
    registry = root / "src/indicators/registry.py"
    catalog = root / "src/indicators/mother_catalog.py"
    backups = root / "database/backups"
    tests_src = Path(__file__).resolve().parent / "tests/test_code100_stage02_batch3.py"
    if not registry.is_file() or not catalog.is_file() or not (root/"src/indicators/volume.py").is_file() or not (root/"src/indicators/price_structure.py").is_file():
        raise SystemExit("ERROR: run from BEHZAD_AI root; required indicator modules are missing")
    rtext = registry.read_text(encoding="utf-8")
    ctext = catalog.read_text(encoding="utf-8")
    if MARKER not in rtext:
        anchor = "MISSING_FUNCTIONS = sorted(set(INDICATORS) - set(FUNCTIONS))"
        if anchor not in rtext:
            raise SystemExit("CODE100_ABORT: registry insertion point missing; no files changed")
        rtext = rtext.replace(anchor, REGISTRY_BLOCK + "\n" + anchor, 1)
    if ALIAS_MARKER not in ctext:
        tree = ast.parse(ctext)
        aliases_node = next((n for n in ast.walk(tree) if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "aliases" for t in n.targets) and isinstance(n.value, ast.Dict)), None)
        if aliases_node is None:
            raise SystemExit("CODE100_ABORT: mother catalog aliases dictionary missing")
        lines = ctext.splitlines(keepends=True)
        insertion = [f"    {ALIAS_MARKER}\n"] + [f'        "{k}": "{v}",\n' for k,v in ALIASES.items()]
        lines[aliases_node.end_lineno-1:aliases_node.end_lineno-1] = insertion
        ctext = "".join(lines)
    ast.parse(rtext); ast.parse(ctext)
    backups.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = backups / f"pre_code100_{stamp}"
    backup.mkdir()
    for path in (registry, catalog):
        dest = backup / path.relative_to(root)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
    test_dst = root / "tests/test_code100_stage02_batch3.py"
    test_created = not test_dst.exists()
    if test_dst.exists():
        shutil.copy2(test_dst, backup / "test_code100_stage02_batch3.py")
    try:
        registry.write_text(rtext, encoding="utf-8")
        catalog.write_text(ctext, encoding="utf-8")
        if test_created:
            shutil.copy2(tests_src, test_dst)
        for p in (registry, catalog):
            subprocess.run([sys.executable, "-m", "py_compile", str(p.relative_to(root))], cwd=root, check=True)
        subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_code100_stage02_batch3.py"], cwd=root, check=True)
        subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=root, check=True)
        sys.path.insert(0, str(root))
        from src.indicators import registry as reg
        from src.indicators.mother_catalog import build_mapped_catalog
        mapped = {x["exact_name"]:x for x in build_mapped_catalog(reg.CATALOG)}
        for name,key in EXPECTED.items():
            assert mapped[name]["implementation_key"] == key
            assert mapped[name]["implementation_status"] == "implemented"
            assert callable(reg.FUNCTIONS[key])
    except Exception:
        shutil.copy2(backup/registry.relative_to(root), registry)
        shutil.copy2(backup/catalog.relative_to(root), catalog)
        if test_created:
            test_dst.unlink(missing_ok=True)
        raise
    print("CODE 100 INSTALL: PASS")
    print("BACKUP:", backup)
    print("STAGE02_MOTHER_REFERENCES: NVI, PVI, VOLUME_ROC, SUPPORT_RESISTANCE_ZONES, MARKET_STRUCTURE")
    print("MOTHER_REFERENCES: 5/5 MAPPED TO EXECUTABLE FUNCTIONS")
    print("DATABASE_MODIFIED: NO")
    print("MIGRATION_ADDED: NO")
    print("TRADING_SIGNALS: NONE")
    print("FULL_TEST_SUITE: PASS")

if __name__ == "__main__":
    main()
