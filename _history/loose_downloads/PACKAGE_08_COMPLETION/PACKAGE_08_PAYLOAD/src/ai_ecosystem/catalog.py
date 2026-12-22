from __future__ import annotations
import json, platform, sys
from pathlib import Path

_DATA = json.loads((Path(__file__).with_name("catalog.json")).read_text(encoding="utf-8"))

def categories():
    return {k: list(v.split("|")) for k,v in _DATA["categories"].items()}

def all_components():
    return [dict(x) for x in _DATA["entries"]]

def get_component(name_or_id):
    key=str(name_or_id).casefold()
    for item in _DATA["entries"]:
        if item["name"].casefold()==key or item["id"].casefold()==key:
            return dict(item)
    raise KeyError(name_or_id)

def runtime_report():
    return {"python":sys.version.split()[0],"implementation":platform.python_implementation(),
            "system":platform.system(),"machine":platform.machine(),"platform":platform.platform(),
            "cuda_detected":False,"cuda_detection_note":"CUDA availability requires a separately validated NVIDIA driver/toolkit/runtime check."}

def plan_profile(profile):
    profiles={
      "termux_core":{"install":[],"reason":"Preserve Android/Termux compatibility; core BEHZAD_AI AI pipeline is dependency-light. No bulk pip installation."},
      "linux_cpu":{"install":["numpy","pandas","scipy","scikit-learn","statsmodels","optuna","mlflow","fastapi","uvicorn"],"reason":"CPU baseline; verify Python and wheel compatibility before installation."},
      "linux_nlp":{"install":["transformers","spacy","nltk","sentence-transformers","tokenizers","stanza"],"reason":"NLP profile; model downloads require network and storage."},
      "linux_vision":{"install":["opencv-python-headless","scikit-image","kornia","albumentations","timm","ultralytics","easyocr"],"reason":"Computer-vision profile; native libraries and model weights may be required."},
      "linux_cuda":{"install":["torch","torchvision","torchaudio","xgboost","lightgbm","catboost","optuna"],"reason":"GPU profile only after matching NVIDIA driver, CUDA and framework build. Use official vendor wheel selector; no CUDA version is guessed."},
      "mlops_server":{"install":["mlflow","fastapi","uvicorn","evidently","prefect"],"reason":"Server profile; production services require separate operational configuration."}
    }
    if profile not in profiles: raise ValueError("unknown profile: "+str(profile))
    return {"profile":profile,**profiles[profile],"automatic_install":False,"requires_operator_review":True}
