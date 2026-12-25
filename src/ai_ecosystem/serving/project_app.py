"""Optional FastAPI adapter backed by the central SQLite model registry.

Install the server profile before importing this module. No second database is
created; all reads/writes use Stage08ProjectIntegration and the central store.
"""
from __future__ import annotations

from src.ai_ecosystem.project_dashboard import dashboard_snapshot
from src.ai_ecosystem.project_integration import Stage08ProjectIntegration

try:
    from fastapi import FastAPI, HTTPException
    from pydantic import BaseModel, Field
except ImportError as exc:  # explicit optional runtime boundary
    raise RuntimeError("FastAPI server profile is required for Stage 08 API serving") from exc

app = FastAPI(title="BEHZAD_AI Stage 08 Persistent Model API", version="0.8.1")


class MonitoringRequest(BaseModel):
    reference_metrics: dict[str, float]
    current_metrics: dict[str, float]
    metric_directions: dict[str, str]
    thresholds: dict[str, float] = Field(default_factory=dict)


@app.get("/health")
def health():
    try:
        integration = Stage08ProjectIntegration()
        integration._require_tables()
        check = integration.db.read_only_health_check()
        if not check.get("ok"):
            raise RuntimeError("central database read-only health check failed")
        return {
            "status": "ok",
            "database": "central_sqlite",
            "persistence": "enabled",
            "integrity": check.get("integrity", "NOT_CHECKED_READ_ONLY_PROFILE"),
            "integrity_check_performed": check.get("integrity_check_performed", False),
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Stage 08 health unavailable: {type(exc).__name__}")


@app.get("/models")
def models(limit: int = 200):
    if not 1 <= limit <= 500:
        raise HTTPException(status_code=422, detail="limit must be 1..500")
    try:
        return dashboard_snapshot(limit=limit)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"model registry unavailable: {type(exc).__name__}")


@app.post("/models/{model_name}/monitor")
def monitor(model_name: str, request: MonitoringRequest):
    try:
        return Stage08ProjectIntegration().record_monitoring(
            model_name, request.reference_metrics, request.current_metrics,
            metric_directions=request.metric_directions, thresholds=request.thresholds)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"monitoring unavailable: {type(exc).__name__}")


class ResearchSnapshotRequest(BaseModel):
    instrument_id: str
    as_of: str
    title: str = "Integrated research snapshot"
    bars: list[dict]
    financial_records: list[dict] = Field(default_factory=list)
    event_observations: list[dict] | None = None
    events: list[dict] | None = None
    model_evaluation: dict | None = None
    model_explainability: dict | None = None
    timeframe: str = "1d"
    max_fundamental_age_days: int | None = None
    event_before: int = 5
    event_after: int = 5


@app.post("/research/snapshot")
def research_snapshot(request: ResearchSnapshotRequest):
    """Compute an in-memory research snapshot; never persists inputs or submits orders."""
    try:
        from src.core.research_orchestration import build_research_snapshot
        from src.reporting.api_contract import research_snapshot_response
        snapshot = build_research_snapshot(**request.dict())
        return research_snapshot_response(snapshot)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"research snapshot unavailable: {type(exc).__name__}")
