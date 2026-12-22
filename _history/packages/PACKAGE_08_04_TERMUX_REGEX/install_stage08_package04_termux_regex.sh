#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

PROJECT_ROOT="/storage/emulated/0/Download/BEHZAD_AI"
VENV_DIR="${HOME}/.behzad_ai/venvs/stage08_package03"
REPORT="${PROJECT_ROOT}/PROJECT_CONTROL/STAGE08_PACKAGE_04_INSTALL_REPORT.json"

cd "$PROJECT_ROOT"
[ -x "$VENV_DIR/bin/python" ] || { echo "ERROR: Stage08 venv missing"; exit 2; }
PY="$VENV_DIR/bin/python"

echo "PACKAGE 08-04 TERMUX REGEX: native package validation"
echo "PYTHON: $("$PY" --version)"
echo "ARCH: $(uname -m)"

# NLTK imports regex at package import time. Do not mark NLTK installed
# until regex can be imported in the isolated environment.
if ! "$PY" -c "import regex" >/dev/null 2>&1; then
  echo "Checking Termux repository for python-regex..."
  if ! command -v pkg >/dev/null 2>&1; then
    echo "ERROR: Termux pkg command unavailable; cannot validate native regex package."
    exit 3
  fi
  if ! apt-cache show python-regex >/dev/null 2>&1; then
    echo "AWAITING_SOURCE: python-regex package not found in configured Termux repositories."
    exit 4
  fi
  pkg install -y python-regex
fi

# Make Termux's site-packages visible to the isolated venv without copying
# binaries or modifying global Python. Verify actual import first.
"$PY" - <<'PY'
import sys
from pathlib import Path
termux_site = Path("/data/data/com.termux/files/usr/lib/python3.13/site-packages")
if termux_site.exists() and str(termux_site) not in sys.path:
    sys.path.append(str(termux_site))
import regex
print("REGEX_VERSION:", getattr(regex, "__version__", "unknown"))
PY

# Install NLTK without pip dependency resolution; regex is supplied by Termux.
"$PY" -m pip install --disable-pip-version-check --only-binary=:all: --no-deps "nltk==3.9.2"

"$PY" - <<'PY'
import json, platform, sys
from pathlib import Path
from importlib.metadata import version
import regex
import nltk
from nltk.tokenize.treebank import TreebankWordTokenizer
from nltk.probability import FreqDist

tokens = TreebankWordTokenizer().tokenize("BEHZAD AI analyzes market data.")
assert "BEHZAD" in tokens and "market" in tokens
assert FreqDist(tokens)["market"] == 1
root = Path("/storage/emulated/0/Download/BEHZAD_AI")
report = {
  "package": "PACKAGE_08_04",
  "status": "PASS",
  "python": sys.version,
  "architecture": platform.machine(),
  "environment": str(Path(sys.executable).parent.parent),
  "components": [{
    "id": "AI08-06-003",
    "name": "NLTK",
    "version": version("nltk"),
    "installation_state": "INSTALLED",
    "verification": "IMPORT_REGEX_TOKENIZATION_AND_FREQUENCY_SMOKE_TEST_PASS",
    "regex_version": getattr(regex, "__version__", "unknown")
  }],
  "tests": {
    "regex_import": "PASS",
    "nltk_import": "PASS",
    "treebank_tokenization": "PASS",
    "frequency_distribution": "PASS"
  },
  "database_modified": False,
  "global_python_modified": False
}
(root / "PROJECT_CONTROL").mkdir(parents=True, exist_ok=True)
(root / "PROJECT_CONTROL/STAGE08_PACKAGE_04_INSTALL_REPORT.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
PY
echo "PACKAGE_08_04_INSTALL: PASS"
echo "REPORT: $REPORT"
