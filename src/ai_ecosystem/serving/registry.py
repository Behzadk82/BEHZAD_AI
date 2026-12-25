"""Thread-safe process-local model registry with explicit research promotion gates."""
from __future__ import annotations

import json
import math
from collections.abc import Mapping
from threading import RLock


def _finite_json(value, path="metadata"):
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{path} contains a non-finite number")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _finite_json(item, f"{path}[{index}]")
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"{path} keys must be strings")
            _finite_json(item, f"{path}.{key}")
        return
    raise ValueError(f"{path} contains unsupported value type")


class InMemoryModelRegistry:
    """Process-local registry; restart loses entries by design.

    Registration creates candidates. Promotion requires explicit operator
    approval and a documented chronological out-of-sample evaluation.
    """
    def __init__(self):
        self._models = {}
        self._lock = RLock()

    @staticmethod
    def _model_identity(model_id, model):
        if not isinstance(model_id, str) or not model_id.strip():
            raise ValueError("model_id must be a non-empty string")
        if not hasattr(model, "predict"):
            raise ValueError("model must implement predict")
        return model_id.strip()

    def register(self, model_id: str, model, *, metadata=None):
        """Backward-compatible non-promoted registration."""
        model_id = self._model_identity(model_id, model)
        meta = dict(metadata or {})
        _finite_json(meta)
        with self._lock:
            if model_id in self._models:
                raise ValueError(f"model already registered: {model_id}")
            self._models[model_id] = {
                "model": model,
                "metadata": meta,
                "status": "registered_in_memory",
                "model_card": None,
                "evaluation": None,
            }
        return {"model_id": model_id, "status": "registered_in_memory"}

    def register_candidate(self, model_id: str, model, *, model_card, evaluation):
        model_id = self._model_identity(model_id, model)
        if not isinstance(model_card, Mapping):
            raise ValueError("model_card must be a mapping")
        required = ("model_name", "model_version", "task", "feature_names", "dataset_hash")
        if any(key not in model_card for key in required):
            raise ValueError("model_card is missing required identity fields")
        features = model_card["feature_names"]
        if not isinstance(features, (list, tuple)) or not features:
            raise ValueError("model_card feature_names must be non-empty")
        if len(set(features)) != len(features) or any(
            not isinstance(name, str) or not name.strip() for name in features
        ):
            raise ValueError("model_card feature_names must be unique non-empty strings")
        digest = model_card["dataset_hash"]
        if not isinstance(digest, str) or len(digest) != 64 or any(
            char not in "0123456789abcdefABCDEF" for char in digest
        ):
            raise ValueError("model_card dataset_hash must be a SHA-256 digest")
        if not isinstance(evaluation, Mapping):
            raise ValueError("evaluation must be a mapping")
        if evaluation.get("evaluation_scope") != "out_of_sample_chronological_holdout":
            raise ValueError("candidate requires chronological out-of-sample evaluation")
        if evaluation.get("leakage_guard") is not True:
            raise ValueError("candidate evaluation must pass leakage_guard")
        sample_count = evaluation.get("sample_count")
        if isinstance(sample_count, bool) or not isinstance(sample_count, int) or sample_count < 1:
            raise ValueError("evaluation sample_count must be a positive integer")
        _finite_json(dict(model_card), "model_card")
        _finite_json(dict(evaluation), "evaluation")
        with self._lock:
            if model_id in self._models:
                raise ValueError(f"model already registered: {model_id}")
            self._models[model_id] = {
                "model": model,
                "metadata": {"task": model_card["task"], "dataset_hash": digest},
                "model_card": dict(model_card),
                "evaluation": dict(evaluation),
                "status": "candidate",
            }
        return {"model_id": model_id, "status": "candidate"}

    def promote(self, model_id: str, *, approved=False):
        if approved is not True:
            raise PermissionError("explicit operator approval is required")
        with self._lock:
            if model_id not in self._models:
                raise KeyError(model_id)
            record = self._models[model_id]
            if record["status"] != "candidate":
                raise ValueError("only a registered candidate can be promoted")
            evaluation = record["evaluation"] or {}
            if evaluation.get("evaluation_scope") != "out_of_sample_chronological_holdout":
                raise ValueError("out-of-sample evaluation is required")
            if evaluation.get("leakage_guard") is not True:
                raise ValueError("leakage guard is required")
            record["status"] = "approved_for_research_serving"
        return {"model_id": model_id, "status": "approved_for_research_serving"}

    def get(self, model_id: str):
        with self._lock:
            if model_id not in self._models:
                raise KeyError(model_id)
            record = self._models[model_id]
            return {
                "model": record["model"],
                "metadata": dict(record["metadata"]),
                "model_card": dict(record["model_card"]) if record["model_card"] else None,
                "evaluation": dict(record["evaluation"]) if record["evaluation"] else None,
                "status": record["status"],
            }

    def list(self):
        with self._lock:
            return [
                {
                    "model_id": key,
                    "metadata": dict(value["metadata"]),
                    "status": value["status"],
                }
                for key, value in sorted(self._models.items())
            ]

    def clear(self):
        with self._lock:
            self._models.clear()


registry = InMemoryModelRegistry()
