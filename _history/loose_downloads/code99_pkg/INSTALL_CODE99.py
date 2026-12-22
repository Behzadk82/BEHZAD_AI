from __future__ import annotations
import ast, shutil, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path.cwd().resolve()
CATALOG = ROOT / "src/indicators/mother_catalog.py"
BACKUPS = ROOT / "database/backups"
PACKAGE = Path(__file__).resolve().parent
MARKER = "# BEHZAD_CODE99_STAGE02_BATCH2_ALIASES_V1"

if not (ROOT / "src/indicators/registry.py").is_file() or not CATALOG.is_file():
    raise SystemExit("ERROR: run installer from BEHZAD_AI project root")
original = CATALOG.read_text(encoding="utf-8")
if MARKER in original:
    print("CODE99 aliases already installed; validating")
else:
    tree = ast.parse(original)
    aliases_node = next((n for n in ast.walk(tree) if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "aliases" for t in n.targets) and isinstance(n.value, ast.Dict)), None)
    if aliases_node is None:
        raise SystemExit("ERROR: mother catalog aliases dictionary not found; no files changed")
    lines = original.splitlines(keepends=True)
    insert_at = aliases_node.end_lineno - 1
    block = [f"    {MARKER}\n",
             '        "ELDER_RAY_INDEX": "ELDER_RAY",\n',
             '        "RELATIVE_MOMENTUM_INDEX": "RMI",\n',
             '        "KELTNER_CHANNELS": "KELTNER",\n',
             '        "DONCHIAN_CHANNELS": "DONCHIAN",\n',
             '        "STANDARD_DEVIATION": "ROLLING_STD",\n']
    # Insert entries before the closing brace of the existing aliases dict.
    lines[insert_at-1:insert_at-1] = block
    updated = "".join(lines)
    ast.parse(updated)
    BACKUPS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = BACKUPS / f"pre_code99_{stamp}"
    backup.mkdir()
    shutil.copy2(CATALOG, backup / CATALOG.name)
    CATALOG.write_text(updated, encoding="utf-8")

# Install focused tests in the project's test tree, retaining previous version.
test_dest = ROOT / "tests/test_code99_stage02_batch2.py"
test_dest.parent.mkdir(parents=True, exist_ok=True)
if test_dest.exists():
    backup = BACKUPS / f"pre_code99_tests_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copy2(test_dest, backup / test_dest.name)
shutil.copy2(PACKAGE / "tests/test_code99_stage02_batch2.py", test_dest)

try:
    subprocess.run([sys.executable, "-m", "py_compile", "src/indicators/mother_catalog.py"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_code99_stage02_batch2.py"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, check=True)
    sys.path.insert(0, str(ROOT))
    from src.indicators import registry
    from src.indicators.mother_catalog import build_mapped_catalog
    mapped = {x["exact_name"]: x for x in build_mapped_catalog(registry.CATALOG)}
    expected = {"Elder Ray Index":"ELDER_RAY", "Relative Momentum Index":"RMI", "Keltner Channels":"KELTNER", "Donchian Channels":"DONCHIAN", "Standard Deviation":"ROLLING_STD"}
    assert all(mapped[n]["implementation_key"] == k and callable(registry.FUNCTIONS[k]) for n,k in expected.items())
except Exception:
    # Restore catalog from the newest pre-code99 backup if this run made a change.
    candidates = sorted(BACKUPS.glob("pre_code99_*/mother_catalog.py"), key=lambda p:p.stat().st_mtime, reverse=True)
    if candidates:
        shutil.copy2(candidates[0], CATALOG)
    test_dest.unlink(missing_ok=True)
    raise
print("CODE 99 INSTALL: PASS")
print("STAGE02_MOTHER_REFERENCES: ELDER_RAY, RMI, KELTNER, DONCHIAN, STANDARD_DEVIATION")
print("MOTHER_REFERENCES: 5/5 MAPPED TO EXISTING EXECUTABLE FUNCTIONS")
print("DATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("TRADING_SIGNALS: NONE")
print("FULL_TEST_SUITE: PASS")
