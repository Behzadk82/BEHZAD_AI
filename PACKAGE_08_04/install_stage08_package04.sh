#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

PROJECT_ROOT="/storage/emulated/0/Download/BEHZAD_AI"
VENV_DIR="${HOME}/.behzad_ai/venvs/stage08_package03"
REPORT="${PROJECT_ROOT}/PROJECT_CONTROL/STAGE08_PACKAGE_04_INSTALL_REPORT.json"
INVENTORY="${PROJECT_ROOT}/PROJECT_CONTROL/STAGE08_LOCAL_INSTALL_STATUS.json"

echo "PACKAGE 08-04: NLTK Termux isolated installation"
cd "$PROJECT_ROOT"

if [ ! -x "$VENV_DIR/bin/python" ]; then
  echo "ERROR: shared Stage08 virtual environment not found: $VENV_DIR"
  echo "Run PACKAGE_08_03_FIXED successfully first."
  exit 2
fi

PY="$VENV_DIR/bin/python"
echo "PYTHON: $("$PY" --version)"
echo "ARCH: $(uname -m)"
echo "VENV: $VENV_DIR"

# Binary-only policy: never compile native extensions on the Android device.
"$PY" -m pip install --disable-pip-version-check --only-binary=:all: nltk

"$PY" - <<'PY'
import json
import platform
import sys
from pathlib import Path
from importlib.metadata import version
import nltk
from nltk.tokenize import TreebankWordTokenizer
from nltk.probability import FreqDist

tokens = TreebankWordTokenizer().tokenize("BEHZAD AI analyzes market data.")
assert tokens and "BEHZAD" in tokens
freq = FreqDist(tokens)
assert freq["market"] == 1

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
        "verification": "IMPORT_TOKENIZATION_AND_FREQUENCY_SMOKE_TEST_PASS"
    }],
    "tests": {
        "nltk_import": "PASS",
        "treebank_tokenization_without_external_corpus": "PASS",
        "frequency_distribution": "PASS"
    },
    "database_modified": False,
    "global_python_modified": False,
    "external_corpora_downloaded": False
}
(root / "PROJECT_CONTROL").mkdir(parents=True, exist_ok=True)
(root / "PROJECT_CONTROL/STAGE08_PACKAGE_04_INSTALL_REPORT.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)

inventory_path = root / "PROJECT_CONTROL/STAGE08_LOCAL_INSTALL_STATUS.json"
if inventory_path.exists():
    data = json.loads(inventory_path.read_text(encoding="utf-8"))
    rows = data.get("components", data.get("component_results", []))
    if isinstance(rows, list):
        for row in rows:
            if row.get("id") == "AI08-06-003":
                row["installation_state"] = "INSTALLED"
                row["version"] = version("nltk")
                row["verification"] = "IMPORT_TOKENIZATION_AND_FREQUENCY_SMOKE_TEST_PASS"
        if isinstance(data.get("summary"), dict):
            states = [r.get("installation_state") for r in rows]
            for state in ("INSTALLED", "MISSING", "MANUAL_CHECK", "EXTERNAL_OR_REFERENCE"):
                data["summary"][state] = states.count(state)
            data["summary"]["total"] = len(rows)
        inventory_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
print(json.dumps(report, ensure_ascii=False, indent=2))
PY

echo "PACKAGE_08_04_INSTALL: PASS"
echo "REPORT: $REPORT"
