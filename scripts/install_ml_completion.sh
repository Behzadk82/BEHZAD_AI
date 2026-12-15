#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
python - <<'PY'
from src.core.config import load_settings
from src.core.database import Database
s=load_settings()
db=Database(s.database_path,s.busy_timeout_ms)
if s.database_path.exists():
    backup=db.backup(s.backup_dir)
    print("DATABASE_BACKUP:", backup)
else:
    raise SystemExit("CENTRAL DATABASE NOT FOUND; refusing installation")
PY
python -m compileall -q src server
python -m pytest -q --ignore=database/backups
python - <<'PY'
from src.core.config import load_settings
from src.core.database import Database
from src.quant_ai_sentiment import ml_pipeline
s=load_settings()
print("CENTRAL_DATABASE:", s.database_path)
print("DATABASE_HEALTH:", Database(s.database_path,s.busy_timeout_ms).health_check())
print("ML_CORE_IMPORT: PASS")
print("CLASSIFICATION:", ml_pipeline.evaluate_classification([1,1,0,0],[1,0,0,1]))
print("REGRESSION:", ml_pipeline.evaluate_regression([1,2,3],[1,3,2]))
PY
echo "ML COMPLETION INSTALLATION AND TESTS: PASS"
