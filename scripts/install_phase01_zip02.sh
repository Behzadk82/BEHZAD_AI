#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ ! -f main.py || ! -f src/core/database.py ]]; then
  echo "ERROR: This ZIP must be merged into the existing BEHZAD_AI project root."
  exit 2
fi
if ! command -v python >/dev/null 2>&1; then
  echo "ERROR: Python is missing. Install it with: pkg install python -y"
  exit 2
fi
python -m src.data.cli init
python -m unittest discover -s tests -t . -v
python main.py health
printf '\n===== PHASE 01 ZIP 02 INSTALL CHECKS FINISHED =====\n'
