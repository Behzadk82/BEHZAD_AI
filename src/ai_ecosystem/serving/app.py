"""Optional FastAPI inference surface. No data ingestion or persistence."""
from __future__ import annotations

import math
from numbers import Real

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .registry import registry


app = FastAPI(
    title="BEHZAD_AI Stage 08 Model Serving",
    version="0.9.0",
    description=(
        "In-memory model serving. Persistence and market-data integration "
        "remain explicitly disabled."
    ),
)


class PredictionRequest(BaseModel):
    rows: list[list[float]] = Field(min_length=1, max_length=10000)


@app.get("/health")
def health():
    return {
        "status": "available",
        "registry": "in_memory",
        "persistence": "disabled",
        "market_data": "not_connected",
        "real_order_submission": "disabled",
    }


@app.get("/models")
def models():
    """Return the model-health shape consumed by the frontend dashboard."""
    items = []
    for item in registry.list():
        metadata = item.get("metadata") or {}
        metrics = metadata.get("metrics", {})
        alerts = metadata.get("alerts", [])
        items.append({
            "modelId": item["model_id"],
            "version": metadata.get("model_version", metadata.get("version", "unknown")),
            "status": metadata.get("status", "registered_in_memory"),
            "metrics": metrics if isinstance(metrics, dict) else {},
            "alerts": alerts if isinstance(alerts, list) else [],
            "lastEvaluatedAt": metadata.get(
                "lastEvaluatedAt", metadata.get("last_evaluated_at")
            ),
        })
    return {"models": items, "source": "in_memory_registry", "persistence": "disabled"}


@app.post("/predict/{model_id}")
def predict(model_id: str, request: PredictionRequest):
    try:
        item = registry.get(model_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="model not registered")

    rows = request.rows
    if not rows or len(rows) > 10000:
        raise HTTPException(status_code=422, detail="row count is outside the accepted range")
    width = len(rows[0])
    if width == 0 or width > 1000 or any(len(row) != width for row in rows):
        raise HTTPException(status_code=422, detail="prediction rows must have one consistent non-empty width")
    for row_index, row in enumerate(rows):
        for value_index, value in enumerate(row):
            if isinstance(value, bool) or not math.isfinite(float(value)):
                raise HTTPException(
                    status_code=422,
                    detail=f"non-finite or invalid input at row {row_index}, column {value_index}",
                )

    try:
        result = item["model"].predict(rows)
        predictions = list(result)
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=f"prediction failed: {type(exc).__name__}",
        ) from exc

    for index, value in enumerate(predictions):
        if isinstance(value, Real) and not isinstance(value, bool):
            if not math.isfinite(float(value)):
                raise HTTPException(status_code=422, detail=f"model returned non-finite prediction at index {index}")

    return {
        "model_id": model_id,
        "predictions": predictions,
        "persistence": "disabled",
    }
