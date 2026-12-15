#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ ! -f main.py || ! -f src/core/database.py || ! -f src/indicators/engine.py ]]; then
  echo "ERROR: Merge this ZIP into the existing BEHZAD_AI project root."
  exit 2
fi
if ! command -v python >/dev/null 2>&1; then
  echo "ERROR: Python is missing. Run: pkg install python -y"
  exit 2
fi
python -m src.technical_analysis.cli init
python -m unittest discover -s tests -t . -v
python main.py health
python -m src.technical_analysis.cli health
printf '\n===== PHASE 03 INSTALL CHECKS FINISHED =====\n'
