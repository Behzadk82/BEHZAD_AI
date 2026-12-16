#!/usr/bin/env bash
# Reproducible GitHub Codespaces / Debian development environment for BEHZAD_AI.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
export DEBIAN_FRONTEND=noninteractive

sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  git wget curl clang build-essential make vim nano openssh-client proot \
  tar zip unzip htop neofetch ruby-full php-cli golang-go perl ca-certificates

python -m venv .venv
.venv/bin/python -m pip install --upgrade pip setuptools wheel
.venv/bin/python -m pip install -r requirements-dev-termux.txt

if command -v npm >/dev/null 2>&1; then
  sudo npm install --global yarn pm2 code-server
else
  echo "npm missing: Node.js feature did not provision npm." >&2
  exit 1
fi

echo "=== BEHZAD_AI CODESPACES TOOLCHAIN ==="
python --version
node --version
npm --version
git --version
for c in clang make vim nano ssh proot ruby php go perl htop neofetch yarn pm2 code-server; do
  command -v "$c" >/dev/null 2>&1 || { echo "Missing command: $c" >&2; exit 1; }
done
.venv/bin/python - <<'PY'
import importlib.util
modules = ("jupyterlab", "numpy", "pandas", "matplotlib", "requests", "flask", "fastapi", "openai")
missing = [m for m in modules if importlib.util.find_spec(m) is None]
if missing:
    raise SystemExit("Missing Python modules: " + ", ".join(missing))
print("Python development modules: PASS")
PY
echo "CODESPACES_SETUP=PASS"
