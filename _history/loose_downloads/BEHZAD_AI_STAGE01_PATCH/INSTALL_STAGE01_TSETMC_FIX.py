from pathlib import Path
from datetime import datetime, timezone
import shutil, subprocess, sys
PACKAGE=Path(__file__).resolve().parent
TARGET=Path.home()/"storage/downloads/BEHZAD_AI"
if not TARGET.exists(): TARGET=Path("/storage/emulated/0/Download/BEHZAD_AI")
if not (TARGET/"src/data/providers.py").exists(): raise SystemExit("BEHZAD_AI project not found")
backup=TARGET/"database/backups"/("pre_stage01_tsetmc_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
backup.mkdir(parents=True,exist_ok=True)
files=["src/data/providers.py","src/data/service.py"]
for rel in files:
 p=TARGET/rel; q=backup/rel; q.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,q)
try:
 for rel in files: shutil.copy2(PACKAGE/"payload"/rel,TARGET/rel)
 tests=TARGET/"tests/test_stage01_market_watch_normalization.py"
 tests.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(PACKAGE/"payload/tests/test_stage01_market_watch_normalization.py",tests)
 result=subprocess.run([sys.executable,"-m","unittest","tests.test_stage01_market_watch_normalization"],cwd=TARGET)
 if result.returncode: raise RuntimeError("Stage 01 tests failed")
 print("STAGE01_TSETMC_PATCH: PASS")
 print("BACKUP:",backup)
 print("NOTE: parser fixture tests do not prove live TSETMC access")
except Exception:
 for rel in files: shutil.copy2(backup/rel,TARGET/rel)
 raise
