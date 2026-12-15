#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
for f in main.py src/core/database.py src/core/config.py database/schema/0004_technical_analysis.sql; do
 [[ -f "$f" ]] || { echo "ERROR: missing prerequisite: $f"; exit 2; }
done
python - <<'PY'
from src.finance_bundle.service import FinanceResearchService
s=FinanceResearchService()
applied=s.initialize()
print({"applied_migrations":applied,"database":str(s.db.path)})
PY
python -m unittest discover -s tests -t . -v
python main.py health
printf '\\n===== PHASE 04-06 INSTALL CHECKS FINISHED =====\\n'
