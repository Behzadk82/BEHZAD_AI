import json
import re
import shutil
from pathlib import Path
from importlib import metadata

src = Path("PROJECT_CONTROL/PACKAGE_08_COMPLETION_REPORT.json")
if not src.exists():
    raise SystemExit("ERROR: PACKAGE_08_COMPLETION_REPORT.json not found")

report = json.loads(src.read_text(encoding="utf-8"))
results = []

for item in report.get("component_results", []):
    name = item.get("name", "")
    dist = item.get("pip_distribution")
    typ = item.get("component_type", "")
    state = "NOT_APPLICABLE"
    version = None

    if dist:
        package = re.split(r"[\[<>=!~; ]", dist, 1)[0].strip()
        try:
            version = metadata.version(package)
            state = "INSTALLED"
        except metadata.PackageNotFoundError:
            state = "MISSING"
    elif typ in ("cloud_or_managed_service", "framework_or_benchmark"):
        state = "EXTERNAL_OR_REFERENCE"
    else:
        binary_map = {
            "Git": ["git"],
            "Conda": ["conda"],
            "Miniconda": ["conda"],
            "Anaconda": ["conda"],
            "NVIDIA CUDA Toolkit": ["nvcc"],
            "NVIDIA GPU Driver": ["nvidia-smi"],
            "Ollama": ["ollama"],
            "llama.cpp": ["llama-cli", "llama-server"],
            "Tesseract": ["tesseract"],
            "Docker": ["docker"],
        }
        candidates = binary_map.get(name, [])
        found = next((shutil.which(x) for x in candidates
                      if shutil.which(x)), None)
        state = "INSTALLED" if found else "MANUAL_CHECK"

    results.append({
        "id": item.get("id"),
        "name": name,
        "type": typ,
        "pip_distribution": dist,
        "installation_state": state,
        "version": version
    })

summary = {}
for x in results:
    summary[x["installation_state"]] = summary.get(x["installation_state"], 0) + 1

out = {
    "stage": 8,
    "total": len(results),
    "summary": summary,
    "components": results
}

target = Path("PROJECT_CONTROL/STAGE08_LOCAL_INSTALL_STATUS.json")
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(
    json.dumps(out, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print(json.dumps(summary, ensure_ascii=False, indent=2))
print("REPORT:", target.resolve())
