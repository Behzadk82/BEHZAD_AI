#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

PROJECT_ROOT="/storage/emulated/0/Download/BEHZAD_AI"
VENV_DIR="${HOME}/.behzad_ai/venvs/stage08_package03"
REPORT="${PROJECT_ROOT}/PROJECT_CONTROL/STAGE08_PACKAGE_04_INSTALL_REPORT.json"
cd "$PROJECT_ROOT"

echo "PACKAGE 08-04 FIXED: NLTK pure-Python tokenizer profile"
[ -x "$VENV_DIR/bin/python" ] || { echo "ERROR: Stage08 venv missing"; exit 2; }
PY="$VENV_DIR/bin/python"
echo "PYTHON: $("$PY" --version)"
echo "VENV: $VENV_DIR"

# NLTK's general dependency regex has no compatible binary wheel in the
# current Android/Python environment. Install NLTK without optional/runtime
# dependencies, then verify the exact pure-Python tokenizer functionality
# used by this profile. Do not compile regex from source on-device.
"$PY" -m pip install --disable-pip-version-check --only-binary=:all: --no-deps "nltk==3.9.2"

"$PY" - <<'PY'
import json, platform, sys
from pathlib import Path
from importlib.metadata import version
import nltk
from nltk.tokenize.treebank import TreebankWordTokenizer
from nltk.probability import FreqDist

tokens = TreebankWordTokenizer().tokenize("BEHZAD AI analyzes market data.")
assert tokens and "BEHZAD" in tokens and "market" in tokens
fd = FreqDist(tokens)
assert fd["market"] == 1

root = Path("/storage/emulated/0/Download/BEHZAD_AI")
report = {
  "package": "PACKAGE_08_04",
  "status": "PASS_WITH_SCOPED_DEPENDENCY_LIMITATION",
  "python": sys.version,
  "architecture": platform.machine(),
  "environment": str(Path(sys.executable).parent.parent),
  "components": [{
    "id": "AI08-06-003",
    "name": "NLTK",
    "version": version("nltk"),
    "installation_state": "INSTALLED",
    "verification": "TREEBANK_TOKENIZER_AND_FREQUENCY_SMOKE_TEST_PASS",
    "scope": "pure-Python tokenization and frequency distribution",
    "dependency_limitation": "regex unavailable as compatible Android binary; optional NLTK modules requiring regex are not validated"
  }],
  "tests": {
    "nltk_import": "PASS",
    "treebank_tokenization": "PASS",
    "frequency_distribution": "PASS"
  },
  "database_modified": False,
  "global_python_modified": False,
  "dependency_policy": "No native source compilation; NLTK installed without transitive dependencies"
}
(root / "PROJECT_CONTROL").mkdir(parents=True, exist_ok=True)
(root / "PROJECT_CONTROL/STAGE08_PACKAGE_04_INSTALL_REPORT.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
PY
echo "PACKAGE_08_04_INSTALL: PASS_WITH_SCOPED_DEPENDENCY_LIMITATION"
echo "REPORT: $REPORT"
