#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

ROOT="/storage/emulated/0/Download/BEHZAD_AI"
VENV="/data/data/com.termux/files/home/.behzad_ai/venvs/stage08_package03"
PY="$VENV/bin/python"
PIP="$PY -m pip"
REPORT="$ROOT/PROJECT_CONTROL/STAGE08_PACKAGE_05_INSTALL_REPORT.json"
mkdir -p "$ROOT/PROJECT_CONTROL"

echo "PACKAGE 08-05: Plotly visualization runtime"
echo "PYTHON: $("$PY" --version 2>&1)"
echo "ARCH: $(uname -m)"

if [ ! -x "$PY" ]; then
  echo "FAIL: stage08 virtual environment not found: $VENV" >&2
  exit 2
fi

"$PY" -m pip install --disable-pip-version-check --only-binary=:all: "plotly==6.5.0"

"$PY" - <<'PY'
import json
import plotly
import plotly.graph_objects as go
from plotly.utils import PlotlyJSONEncoder

fig = go.Figure(data=[go.Scatter(x=[1, 2, 3], y=[2, 1, 4], mode="lines+markers")])
payload = json.dumps(fig, cls=PlotlyJSONEncoder)
decoded = json.loads(payload)
assert plotly.__version__ == "6.5.0", plotly.__version__
assert decoded["data"][0]["type"] == "scatter"
assert decoded["data"][0]["x"] == [1, 2, 3]
assert decoded["data"][0]["y"] == [2, 1, 4]
print("plotly_import: PASS")
print("plotly_scatter_figure_serialization: PASS")
print("PLOTLY_VERSION:", plotly.__version__)
PY

"$PY" - <<'PY'
import importlib.metadata as md, json, os, platform, sys
root="/storage/emulated/0/Download/BEHZAD_AI"
report=os.path.join(root,"PROJECT_CONTROL","STAGE08_PACKAGE_05_INSTALL_REPORT.json")
data={
 "package":"PACKAGE_08_05",
 "stage":"08",
 "component_id":"AI08-14-003",
 "component":"Plotly",
 "distribution":"plotly",
 "version":md.version("plotly"),
 "python":sys.version.split()[0],
 "architecture":platform.machine(),
 "environment":sys.prefix,
 "status":"INSTALLED_AND_SMOKE_TESTED",
 "checks":["plotly_import","plotly_scatter_figure_serialization"],
 "database_changed":False,
 "global_python_changed":False,
 "installation_scope":"stage08_virtual_environment"
}
with open(report,"w",encoding="utf-8") as f:
 json.dump(data,f,ensure_ascii=False,indent=2)
print("REPORT:",report)
print("PACKAGE_08_05_INSTALL: PASS")
PY
