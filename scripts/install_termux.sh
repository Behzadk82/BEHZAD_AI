#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if ! command -v python >/dev/null 2>&1; then
  echo "Python is not installed. Run: pkg install python"
  exit 1
fi
python --version
mkdir -p database/schema database/backups
python main.py init-db
python -m unittest discover -s tests -v
echo
echo "Installation checks completed. Run: python main.py health"
