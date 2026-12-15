#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
[[ -f main.py && -f src/core/database.py && -f src/core/config.py ]] || { echo "ERROR: Merge this additive ZIP into the existing BEHZAD_AI root."; exit 2; }
command -v python >/dev/null 2>&1 || { echo "ERROR: Install Python: pkg install python -y"; exit 2; }
python -m src.indicators.cli init
python -m unittest tests.test_indicators -v
python -m unittest discover -s tests -t . -v
python main.py health
echo "===== PHASE 02 ZIP 01 INSTALL CHECKS FINISHED ====="
