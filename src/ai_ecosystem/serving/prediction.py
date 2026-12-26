"""Strict inference adapter for explicitly approved research models."""
from __future__ import annotations

import math

from ..explainability import summarize_feature_importance


class ModelPredictionService:
    def __init__(self, registry):
        self.registry = registry

    @staticmethod
    def _vector(feature_row, feature_names):
        if not isinstance(feature_row, dict):
            raise ValueError("feature_row must be a mapping keyed by canonical feature names")
        expected, received = set(feature_names), set(feature_row)
        if expected != received:
            missing = sorted(expected - received)
            extra = sorted(received - expected)
            raise ValueError(f"feature schema mismatch; missing={missing}, extra={extra}")
        values = []
        for name in feature_names:
            value = feature_row[name]
            if isinstance(value, bool):
                raise ValueError(f"{name} must be numeric, not boolean")
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(f"{name} must be numeric") from exc
            if not math.isfinite(number):
                raise ValueError(f"{name} must be finite")
            values.append(number)
        return values

    def predict(self, model_id, feature_row):
        record = self.registry.get(model_id)
        if record["status"] != "approved_for_research_serving":
            raise PermissionError("model is not approved for research serving")
        card = record["model_card"]
        if not card:
            raise ValueError("model card is required for schema-safe prediction")
        names = card.get("feature_names")
        if not isinstance(names, (list, tuple)) or not names:
            raise ValueError("model card feature schema is invalid")
        vector = self._vector(feature_row, names)
        output = record["model"].predict([vector])
        if hasattr(output, "tolist"):
            output = output.tolist()
        if not isinstance(output, (list, tuple)) or len(output) != 1:
            raise ValueError("model must return exactly one prediction for one input row")
        prediction = output[0]
        if isinstance(prediction, bool):
            raise ValueError("boolean prediction is not valid")
        if isinstance(prediction, (int, float)) and not math.isfinite(float(prediction)):
            raise ValueError("model returned a non-finite prediction")
        return {
            "model_id": model_id,
            "prediction": prediction,
            "feature_names": list(names),
            "model_status": record["status"],
            "global_feature_importance": summarize_feature_importance(
                record["model"], names
            ),
            "execution_scope": "research_only",
            "order_submission": False,
        }


__all__ = ["ModelPredictionService"]
