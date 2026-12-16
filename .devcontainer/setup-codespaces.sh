#!/usr/bin/env bash
# Provision the BEHZAD_AI GitHub Codespaces development toolchain.
# Termux:API is Android-only and is intentionally not installed in Linux Codespaces.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
export DEBIAN_FRONTEND=noninteractive

sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  git wget curl clang build-essential make vim nano \
  openssh-client proot tar zip unzip htop ruby-full php-cli golang-go perl \
  ca-certificates

# neofetch is not present in every Debian/Ubuntu repository snapshot.
if apt-cache show neofetch >/dev/null 2>&1; then
  sudo apt-get install -y --no-install-recommends neofetch
elif apt-cache show fastfetch >/dev/null 2>&1; then
  sudo apt-get install -y --no-install-recommends fastfetch
  echo "NOTE: neofetch unavailable; fastfetch installed as its maintained alternative."
else
  echo "WARNING: neither neofetch nor fastfetch is available in configured apt repositories."
fi

python -m venv .venv
.venv/bin/python -m pip install --upgrade pip setuptools wheel
.venv/bin/python -m pip install -r requirements-dev-termux.txt

command -v npm >/dev/null 2>&1 || {
  echo "npm missing: Node.js LTS Dev Container feature did not provision npm." >&2
  exit 1
}
sudo npm install --global yarn pm2 code-server

echo "=== BEHZAD_AI CODESPACES TOOLCHAIN ==="
python --version
node --version
npm --version
git --version
for c in clang make vim nano ssh proot ruby php go perl htop yarn pm2 code-server; do
  command -v "$c" >/dev/null 2>&1 || {
    echo "Missing required command: $c" >&2
    exit 1
  }
done

.venv/bin/python - <<'PY'
import importlib.util
modules = ("jupyterlab", "numpy", "pandas", "matplotlib", "requests", "flask", "fastapi", "openai")
missing = [name for name in modules if importlib.util.find_spec(name) is None]
if missing:
    raise SystemExit("Missing Python modules: " + ", ".join(missing))
print("Python development modules: PASS")
PY

echo "CODESPACES_SETUP=PASS"
echo "TERMUX_API=ANDROID_ONLY (install the Android companion app on the phone)"
