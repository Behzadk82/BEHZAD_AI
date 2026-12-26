#!/data/data/com.termux/files/usr/bin/bash
# BEHZAD_AI Termux development environment bootstrap.
# Installs system tools and project-local Python packages without touching project data.

set -Eeuo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'
info(){ printf "${BLUE}[INFO]${NC} %s\n" "$*"; }
ok(){ printf "${GREEN}[OK]${NC} %s\n" "$*"; }
warn(){ printf "${YELLOW}[WARN]${NC} %s\n" "$*"; }
fail(){ printf "${RED}[ERROR]${NC} %s\n" "$*" >&2; exit 1; }
trap 'fail "Installation stopped at line $LINENO. Review the error above; rerunning is safe."' ERR

[[ -d /data/data/com.termux ]] || fail "This installer must run inside Termux."
command -v pkg >/dev/null 2>&1 || fail "Termux pkg command not found."

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

info "BEHZAD_AI project: $PROJECT_ROOT"
info "Updating Termux packages..."
pkg update -y
pkg upgrade -y
ok "Termux packages updated."

info "Installing development and runtime packages..."
SYSTEM_PACKAGES=(
  python nodejs-lts git wget curl clang make vim nano openssh proot
  tar zip unzip htop neofetch termux-api ruby php golang perl
  build-essential
)
pkg install -y "${SYSTEM_PACKAGES[@]}"
ok "System packages installed."

info "Requesting Android shared-storage permission..."
if [[ ! -d "$HOME/storage/shared" ]]; then
  termux-setup-storage
else
  ok "Termux shared-storage link already exists."
fi

PYTHON_BIN="$(command -v python)"
VENV_DIR="$PROJECT_ROOT/.venv"
if [[ ! -x "$VENV_DIR/bin/python" ]]; then
  info "Creating project-local Python virtual environment..."
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi
VENV_PY="$VENV_DIR/bin/python"
"$VENV_PY" -m pip install --upgrade pip setuptools wheel
"$VENV_PY" -m pip install -r "$PROJECT_ROOT/requirements-dev-termux.txt"
ok "Python development packages installed in .venv."

info "Installing Node.js global tools..."
command -v npm >/dev/null 2>&1 || fail "npm was not installed with nodejs-lts."
npm install --global code-server yarn pm2
ok "Node.js tools installed."

info "Verifying installed commands..."
for cmd in python git node npm clang make vim nano ssh tar zip unzip ruby php go perl; do
  command -v "$cmd" >/dev/null 2>&1 || warn "Command not found after install: $cmd"
done
"$VENV_PY" - <<'PY'
import importlib.util
modules = ("jupyterlab", "numpy", "pandas", "matplotlib", "requests", "flask", "fastapi", "openai")
missing = [name for name in modules if importlib.util.find_spec(name) is None]
if missing:
    raise SystemExit("Missing Python modules: " + ", ".join(missing))
print("Python package verification: PASS")
PY
for cmd in code-server yarn pm2; do
  command -v "$cmd" >/dev/null 2>&1 || fail "Missing Node.js tool: $cmd"
done

cat <<EOF

BEHZAD_AI development environment setup: COMPLETE
Project: $PROJECT_ROOT
Python:  $VENV_PY

Useful commands:
  source .venv/bin/activate
  jupyter lab --ip=127.0.0.1
  code-server --bind-addr 127.0.0.1:8080
  pm2 status

The existing SQLite database, project files, and backups are not modified.
The Termux:API Android companion app may need to be installed separately.
EOF
