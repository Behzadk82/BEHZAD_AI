#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
PACKAGE_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$PACKAGE_DIR/.." && pwd)"
cd "$PROJECT_ROOT"
command -v python >/dev/null 2>&1 || { echo "Python missing. Run: pkg install python -y"; exit 2; }
python "$PACKAGE_DIR/install.py" --project-root "$PROJECT_ROOT"
