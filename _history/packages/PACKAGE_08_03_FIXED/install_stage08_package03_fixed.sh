#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

PROJECT_ROOT="/storage/emulated/0/Download/BEHZAD_AI"
VENV_DIR="${HOME}/.behzad_ai/venvs/stage08_package03"
REPORT="${PROJECT_ROOT}/PROJECT_CONTROL/STAGE08_PACKAGE_03_INSTALL_REPORT.json"
INVENTORY="${PROJECT_ROOT}/PROJECT_CONTROL/STAGE08_LOCAL_INSTALL_STATUS.json"

echo "PACKAGE 08-03 FIXED: venv in Termux private home"
cd "$PROJECT_ROOT"

mkdir -p "$(dirname "$VENV_DIR")" "$PROJECT_ROOT/PROJECT_CONTROL"

if [ ! -x "$VENV_DIR/bin/python" ]; then
  # The virtual environment must live in Termux private storage.
  # Android shared storage does not support the symlinks used by venv.
  rm -rf "$VENV_DIR"
  python -m venv --system-site-packages "$VENV_DIR"
fi

PY="$VENV_DIR/bin/python"
PIP="$PY -m pip"

echo "PYTHON: $("$PY" --version)"
echo "ARCH: $(uname -m)"
echo "VENV: $VENV_DIR"

# Binary-only installation prevents unexpected native compilation on Android.
"$PY" -m pip install --disable-pip-version-check --only-binary=:all: networkx gymnasium

"$PY" - <<'PY'
import json
import platform
import sys
from pathlib import Path
import networkx as nx
import gymnasium as gym
from importlib.metadata import version

g = nx.Graph()
g.add_edge("A", "B")
assert nx.shortest_path(g, "A", "B") == ["A", "B"]

env = gym.make("CartPole-v1")
obs, info = env.reset(seed=7)
assert obs is not None
step = env.step(env.action_space.sample())
assert len(step) == 5
env.close()

root = Path("/storage/emulated/0/Download/BEHZAD_AI")
report = {
    "package": "PACKAGE_08_03",
    "status": "PASS",
    "python": sys.version,
    "architecture": platform.machine(),
    "environment": str(Path(sys.executable).parent.parent),
    "components": [
        {
            "id": "AI08-02-009",
            "name": "NetworkX",
            "version": version("networkx"),
            "installation_state": "INSTALLED",
            "verification": "IMPORT_AND_SMOKE_TEST_PASS"
        },
        {
            "id": "AI08-08-001",
            "name": "Gymnasium",
            "version": version("gymnasium"),
            "installation_state": "INSTALLED",
            "verification": "IMPORT_AND_SMOKE_TEST_PASS"
        }
    ],
    "database_modified": False,
    "global_python_modified": False,
    "tests": {
        "networkx_shortest_path": "PASS",
        "gymnasium_cartpole_reset_step": "PASS"
    }
}
(root / "PROJECT_CONTROL").mkdir(parents=True, exist_ok=True)
(root / "PROJECT_CONTROL/STAGE08_PACKAGE_03_INSTALL_REPORT.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)

inventory_path = root / "PROJECT_CONTROL/STAGE08_LOCAL_INSTALL_STATUS.json"
if inventory_path.exists():
    data = json.loads(inventory_path.read_text(encoding="utf-8"))
    rows = data.get("components", data.get("component_results", []))
    if isinstance(rows, list):
        versions = {x["id"]: x["version"] for x in report["components"]}
        for row in rows:
            cid = row.get("id")
            if cid in versions:
                row["installation_state"] = "INSTALLED"
                row["version"] = versions[cid]
                row["verification"] = "IMPORT_AND_SMOKE_TEST_PASS"
        # Preserve the report's existing schema and update summary only when present.
        if isinstance(data.get("summary"), dict):
            states = [r.get("installation_state") for r in rows]
            data["summary"]["total"] = len(rows)
            data["summary"]["INSTALLED"] = states.count("INSTALLED")
            data["summary"]["MISSING"] = states.count("MISSING")
            data["summary"]["MANUAL_CHECK"] = states.count("MANUAL_CHECK")
            data["summary"]["EXTERNAL_OR_REFERENCE"] = states.count("EXTERNAL_OR_REFERENCE")
        inventory_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
print(json.dumps(report, ensure_ascii=False, indent=2))
PY

echo "PACKAGE_08_03_INSTALL: PASS"
echo "REPORT: $REPORT"
