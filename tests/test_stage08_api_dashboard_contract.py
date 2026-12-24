from __future__ import annotations

import math
import pytest

pytest.importorskip("fastapi")

from fastapi import HTTPException
from src.ai_ecosystem.serving.app import PredictionRequest, health, models, predict
from src.ai_ecosystem.serving.registry import registry


class EchoModel:
    def predict(self, rows):
        return [float(row[0]) for row in rows]


def setup_function():
    registry.clear()


def teardown_function():
    registry.clear()


def test_models_endpoint_matches_frontend_dashboard_contract():
    registry.register(
        "baseline-1",
        EchoModel(),
        metadata={
            "version": "1.2.0",
            "status": "evaluated",
            "metrics": {"rmse": 1.25},
            "alerts": [],
            "last_evaluated_at": "2026-12-25T00:00:00+00:00",
        },
    )
    payload = models()
    assert len(payload["models"]) == 1
    item = payload["models"][0]
    assert item["modelId"] == "baseline-1"
    assert item["version"] == "1.2.0"
    assert item["metrics"] == {"rmse": 1.25}
    assert item["lastEvaluatedAt"] == "2026-12-25T00:00:00+00:00"


def test_prediction_rejects_ragged_rows():
    registry.register("echo", EchoModel())
    with pytest.raises(HTTPException) as error:
        predict("echo", PredictionRequest(rows=[[1.0], [1.0, 2.0]]))
    assert error.value.status_code == 422


def test_prediction_rejects_non_finite_inputs():
    registry.register("echo", EchoModel())
    with pytest.raises(HTTPException) as error:
        predict("echo", PredictionRequest(rows=[[math.nan]]))
    assert error.value.status_code == 422


def test_health_discloses_non_persistent_in_memory_scope():
    payload = health()
    assert payload["registry"] == "in_memory"
    assert payload["persistence"] == "disabled"
    assert payload["market_data"] == "not_connected"
    assert payload["real_order_submission"] == "disabled"
