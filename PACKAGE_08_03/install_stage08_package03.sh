#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail
ROOT="/storage/emulated/0/Download/BEHZAD_AI"
cd "$ROOT"
PKG_DIR="$ROOT/PROJECT_CONTROL"
VENV="$ROOT/.venv_stage08_termux"
mkdir -p "$PKG_DIR"

printf '%s\n' 'PACKAGE_08_03: Termux-safe isolated installation'
printf 'PYTHON: '; python --version
printf 'ARCH: '; uname -m

# Isolated environment; existing global Python packages and SQLite are untouched.
if [ ! -x "$VENV/bin/python" ]; then
  python -m venv --system-site-packages "$VENV"
fi

"$VENV/bin/python" -m pip install --upgrade pip
# Binary-only policy: never compile native extensions on the phone in this batch.
"$VENV/bin/python" -m pip install --only-binary=:all: networkx gymnasium

"$VENV/bin/python" - <<'PY'
import json, sys
from importlib import metadata
import networkx
import gymnasium

checks = {
    "networkx": {"distribution": metadata.version("networkx"), "import": networkx.__version__},
    "gymnasium": {"distribution": metadata.version("gymnasium"), "import": gymnasium.__version__},
}
# Functional smoke test: graph operations and a deterministic Gymnasium environment.
g = networkx.Graph()
g.add_edge("A", "B", weight=2)
assert networkx.shortest_path(g, "A", "B") == ["A", "B"]
env = gymnasium.make("CartPole-v1")
obs, info = env.reset(seed=7)
assert obs is not None
result = env.step(env.action_space.sample())
assert len(result) == 5
env.close()

report = {
    "package": "PACKAGE_08_03",
    "python": sys.version,
    "checks": checks,
    "tests": {"networkx_graph_smoke": "PASS", "gymnasium_env_smoke": "PASS"},
    "database_modified": False,
    "global_python_modified": False,
}
with open("PROJECT_CONTROL/STAGE08_PACKAGE_03_INSTALL_REPORT.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)

# Update only these two exact component IDs in the local inventory, if present.
status_path = "PROJECT_CONTROL/STAGE08_LOCAL_INSTALL_STATUS.json"
try:
    with open(status_path, encoding="utf-8") as f:
        status = json.load(f)
    versions = {"AI08-02-009": checks["networkx"]["distribution"],
                "AI08-08-001": checks["gymnasium"]["distribution"]}
    for item in status.get("components", []):
        cid = item.get("id")
        if cid in versions:
            item["installation_state"] = "INSTALLED"
            item["version"] = versions[cid]
            item["verification"] = "IMPORT_AND_SMOKE_TEST_PASS"
    summary = {}
    for item in status.get("components", []):
        key = item.get("installation_state", "UNKNOWN")
        summary[key] = summary.get(key, 0) + 1
    status["summary"] = summary
    with open(status_path, "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=2)
except FileNotFoundError:
    pass
print(json.dumps(report, ensure_ascii=False, indent=2))
PY
printf '\nPACKAGE_08_03_INSTALL: PASS\n'
printf 'REPORT: %s\n' "$PKG_DIR/STAGE08_PACKAGE_03_INSTALL_REPORT.json"
