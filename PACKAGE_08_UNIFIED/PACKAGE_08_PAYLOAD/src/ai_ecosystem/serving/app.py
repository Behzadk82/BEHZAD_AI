"""Optional FastAPI inference surface. No data ingestion or persistence."""
from __future__ import annotations
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from .registry import registry

app=FastAPI(title="BEHZAD_AI Stage 08 Model Serving",version="0.8.0",
            description="In-memory model serving scaffold; persistence and market-data integration are deferred.")

class PredictionRequest(BaseModel):
    rows: list[list[float]]=Field(min_length=1)

@app.get("/health")
def health():
    return {"status":"ok","registry":"in_memory","persistence":"disabled","market_data":"not_connected"}

@app.get("/models")
def models():
    return {"items":registry.list()}

@app.post("/predict/{model_id}")
def predict(model_id: str, request: PredictionRequest):
    try: item=registry.get(model_id)
    except KeyError: raise HTTPException(status_code=404,detail="model not registered")
    try: result=item["model"].predict(request.rows)
    except Exception as exc: raise HTTPException(status_code=422,detail=f"prediction failed: {type(exc).__name__}")
    return {"model_id":model_id,"predictions":list(result),"persistence":"disabled"}
