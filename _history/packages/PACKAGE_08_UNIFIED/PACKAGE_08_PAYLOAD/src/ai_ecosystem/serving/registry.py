"""Process-local model registry. Deliberately non-persistent in this phase."""
from __future__ import annotations
from threading import RLock

class InMemoryModelRegistry:
    def __init__(self):
        self._models={}; self._lock=RLock()
    def register(self, model_id: str, model, *, metadata=None):
        if not model_id or not hasattr(model,"predict"): raise ValueError("model_id and predict-capable model are required")
        with self._lock:
            if model_id in self._models: raise ValueError(f"model already registered: {model_id}")
            self._models[model_id]={"model":model,"metadata":dict(metadata or {})}
        return {"model_id":model_id,"status":"registered_in_memory"}
    def get(self, model_id: str):
        with self._lock:
            if model_id not in self._models: raise KeyError(model_id)
            return self._models[model_id]
    def list(self):
        with self._lock:
            return [{"model_id":k,"metadata":dict(v["metadata"])} for k,v in sorted(self._models.items())]
    def clear(self):
        with self._lock: self._models.clear()

registry=InMemoryModelRegistry()
