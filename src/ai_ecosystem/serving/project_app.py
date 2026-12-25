"""Optional FastAPI adapter backed by the central SQLite model registry.

Install the server profile before importing this module. No second database is
created; all reads/writes use Stage08ProjectIntegration and the central store.
"""
from __future__ import annotations

import os
import secrets

from src.ai_ecosystem.project_dashboard import dashboard_snapshot
from src.ai_ecosystem.project_integration import Stage08ProjectIntegration

try:
    from fastapi import FastAPI, Header, HTTPException, Request
    from fastapi.responses import JSONResponse
    from fastapi.middleware.cors import CORSMiddleware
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


class LifecycleAssessmentRequest(BaseModel):
    candidate_run_id: str
    baseline_run_id: str
    source_authorized: bool
    metric: str = "rmse"
    minimum_test_samples: int = 20
    maximum_relative_degradation: float = 0.0
    metric_direction: str = "lower_is_better"


class LifecyclePromotionRequest(LifecycleAssessmentRequest):
    approved: bool = False


class LifecycleRollbackRequest(BaseModel):
    target_run_id: str | None = None
    approved: bool = False


@app.get("/models/{model_name}/lifecycle")
def model_lifecycle_status(model_name: str):
    try:
        from src.ai_ecosystem.model_lifecycle import PersistentModelLifecycle
        return PersistentModelLifecycle(Stage08ProjectIntegration()).status(model_name)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"model lifecycle unavailable: {type(exc).__name__}")


@app.post("/models/{model_name}/assess")
def assess_model_candidate(model_name: str, request: LifecycleAssessmentRequest):
    try:
        from src.ai_ecosystem.model_lifecycle import PersistentModelLifecycle
        return PersistentModelLifecycle(Stage08ProjectIntegration()).assess(
            model_name, request.candidate_run_id, request.baseline_run_id,
            source_authorized=request.source_authorized, metric=request.metric,
            minimum_test_samples=request.minimum_test_samples,
            maximum_relative_degradation=request.maximum_relative_degradation,
            metric_direction=request.metric_direction,
        )
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"candidate assessment unavailable: {type(exc).__name__}")


def _require_lifecycle_approval(token: str | None) -> None:
    configured = os.environ.get("BEHZAD_AI_LIFECYCLE_ADMIN_TOKEN")
    if not configured:
        raise HTTPException(
            status_code=503,
            detail="research lifecycle promotion is disabled until BEHZAD_AI_LIFECYCLE_ADMIN_TOKEN is configured",
        )
    if not token or not secrets.compare_digest(token, configured):
        raise HTTPException(status_code=403, detail="valid lifecycle approval token is required")


@app.post("/models/{model_name}/promote")
def promote_research_model(
    model_name: str, request: LifecyclePromotionRequest,
    x_lifecycle_approval_token: str | None = Header(default=None),
):
    _require_lifecycle_approval(x_lifecycle_approval_token)
    try:
        from src.ai_ecosystem.model_lifecycle import PersistentModelLifecycle
        return PersistentModelLifecycle(Stage08ProjectIntegration()).promote(
            model_name, request.candidate_run_id, request.baseline_run_id,
            source_authorized=request.source_authorized, approved=request.approved,
            metric=request.metric, minimum_test_samples=request.minimum_test_samples,
            maximum_relative_degradation=request.maximum_relative_degradation,
            metric_direction=request.metric_direction,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=409, detail=f"model promotion blocked: {type(exc).__name__}")


@app.post("/models/{model_name}/rollback")
def rollback_research_model(
    model_name: str, request: LifecycleRollbackRequest,
    x_lifecycle_approval_token: str | None = Header(default=None),
):
    _require_lifecycle_approval(x_lifecycle_approval_token)
    try:
        from src.ai_ecosystem.model_lifecycle import PersistentModelLifecycle
        return PersistentModelLifecycle(Stage08ProjectIntegration()).rollback(
            model_name, target_run_id=request.target_run_id, approved=request.approved,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=409, detail=f"model rollback blocked: {type(exc).__name__}")



class FeatureMonitoringRequest(BaseModel):
    reference_features: dict[str, list[float]]
    current_features: dict[str, list[float]]
    observed_at: str | None = None
    source_ids: list[str] = Field(default_factory=list)
    run_id: str | None = None
    thresholds: dict[str, float] = Field(default_factory=dict)


@app.post("/models/{model_name}/feature-monitor")
def monitor_model_features(model_name: str, request: FeatureMonitoringRequest):
    try:
        from src.ai_ecosystem.model_monitoring import PersistentModelMonitoring
        return PersistentModelMonitoring(Stage08ProjectIntegration()).assess_and_record(
            model_name, request.reference_features, request.current_features,
            observed_at=request.observed_at, thresholds=request.thresholds,
            source_ids=request.source_ids, run_id=request.run_id,
        )
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"feature monitoring unavailable: {type(exc).__name__}")



class DatasetAcceptanceRequest(BaseModel):
    dataset: dict
    source_authorized: bool = False
    calendar_verified: bool = False
    price_basis_verified: bool = False


@app.post("/research/dataset-acceptance")
def research_dataset_acceptance(request: DatasetAcceptanceRequest):
    """Validate caller-supplied dataset metadata in memory; no DB writes."""
    try:
        from src.ai_ecosystem.data_acceptance import (
            assess_research_dataset, build_dataset_manifest,
        )
        result = assess_research_dataset(
            request.dataset,
            source_authorized=request.source_authorized,
            calendar_verified=request.calendar_verified,
            price_basis_verified=request.price_basis_verified,
        )
        return {
            "acceptance": result,
            "manifest": build_dataset_manifest(request.dataset, result),
            "read_only": True,
            "persistence": "disabled",
            "order_execution": False,
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"dataset acceptance unavailable: {type(exc).__name__}")



class SourceStagingPreviewRequest(BaseModel):
    envelope: dict
    field_mapping: dict[str, str]
    mapping_version: str
    record_path: str | None = None


@app.post("/data/stage-preview")
def source_staging_preview(request: SourceStagingPreviewRequest):
    """Run explicit source mapping and quarantine in memory; no persistence."""
    try:
        from src.data.ingestion_pipeline import stage_source_capture
        result = stage_source_capture(
            request.envelope, field_mapping=request.field_mapping,
            mapping_version=request.mapping_version, record_path=request.record_path,
        )
        return {
            "staging": result,
            "read_only": True,
            "persistence": "disabled",
            "order_execution": False,
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"source staging preview unavailable: {type(exc).__name__}")



class SourceCapturePreviewRequest(BaseModel):
    source_id: str
    endpoint: str
    fetched_at: str
    payload: dict | list
    http_status: int = 200
    content_type: str = "application/json"
    request_params: dict = Field(default_factory=dict)
    response_bytes: int | None = None
    max_response_bytes: int = 16777216


@app.post("/data/capture-preview")
def source_capture_preview(request: SourceCapturePreviewRequest):
    """Build a bounded, redacted source envelope from caller-supplied response data."""
    try:
        from src.data.ingestion_pipeline import capture_source_response
        envelope = capture_source_response(
            source_id=request.source_id, endpoint=request.endpoint,
            fetched_at=request.fetched_at, payload=request.payload,
            http_status=request.http_status, content_type=request.content_type,
            request_params=request.request_params,
            response_bytes=request.response_bytes,
            max_response_bytes=request.max_response_bytes,
        )
        return {
            "envelope": envelope,
            "read_only": True,
            "persistence": "disabled",
            "network_access": "disabled",
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"source capture preview unavailable: {type(exc).__name__}")



class SourceReadinessRequest(BaseModel):
    definition: dict
    requested_domain: str
    endpoint: str
    authorization_reference: str | None = None
    terms_reviewed: bool = False
    operator_approved: bool = False
    unofficial_source_acknowledged: bool = False
    observations: list[dict] = Field(default_factory=list)
    now: str | None = None
    budget: dict | None = None


@app.get("/data/source-catalog")
def source_catalog():
    from src.data.source_catalog import default_source_catalog
    catalog = default_source_catalog()
    return {
        "sources": [item.as_dict() for item in catalog.values()],
        "default_policy": "awaiting_review",
        "read_only": True,
        "persistence": "disabled",
    }


@app.post("/data/source-readiness")
def source_readiness(request: SourceReadinessRequest):
    try:
        from src.data.source_readiness import assess_source_readiness
        return assess_source_readiness(
            request.definition, request.requested_domain, request.endpoint,
            authorization_reference=request.authorization_reference,
            terms_reviewed=request.terms_reviewed,
            operator_approved=request.operator_approved,
            unofficial_source_acknowledged=request.unofficial_source_acknowledged,
            observations=request.observations, now=request.now, budget=request.budget,
        )
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"source readiness unavailable: {type(exc).__name__}")



class AcquisitionControlPlanRequest(BaseModel):
    definitions: list[dict]
    last_attempts: dict[str, str] = Field(default_factory=dict)
    now: str | None = None
    max_due: int = 20
    prior_failures: dict[str, dict] = Field(default_factory=dict)
    max_attempts: int = 3
    reconciliation: dict | None = None


@app.post("/data/acquisition-control-plan")
def acquisition_control_plan(request: AcquisitionControlPlanRequest):
    """Plan due sources, retry decisions and count reconciliation without side effects."""
    try:
        from src.data.acquisition_control import build_acquisition_control_plan
        result = build_acquisition_control_plan(
            request.definitions,
            last_attempts=request.last_attempts,
            now=request.now,
            max_due=request.max_due,
            prior_failures=request.prior_failures,
            max_attempts=request.max_attempts,
            reconciliation=request.reconciliation,
        )
        return {
            "plan": result,
            "read_only": True,
            "network_calls": 0,
            "database_writes": 0,
            "order_execution": False,
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"acquisition control plan unavailable: {type(exc).__name__}")



class DataQualityProfileRequest(BaseModel):
    records: list[dict]
    required_fields: list[str]
    key_fields: list[str] = Field(default_factory=lambda: ["instrument_id", "observed_at"])
    numeric_fields: list[str] = Field(default_factory=lambda: ["open", "high", "low", "close", "volume"])
    now: str | None = None
    freshness_sla_hours: float | None = None
    minimum_completeness: float = 0.98


@app.post("/data/quality-profile")
def data_quality_profile(request: DataQualityProfileRequest):
    try:
        from src.data.quality_profile import assess_data_quality
        return {
            "profile": assess_data_quality(
                request.records, required_fields=request.required_fields,
                key_fields=request.key_fields, numeric_fields=request.numeric_fields,
                now=request.now, freshness_sla_hours=request.freshness_sla_hours,
                minimum_completeness=request.minimum_completeness,
            ),
            "read_only": True,
            "persistence": "disabled",
            "records_dropped_silently": False,
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"data quality profile unavailable: {type(exc).__name__}")


class FeatureSnapshotPreviewRequest(BaseModel):
    records: list[dict]
    as_of: str
    identity_fields: list[str] = Field(default_factory=lambda: ["instrument_id", "feature_name"])


@app.post("/data/feature-snapshot/preview")
def feature_snapshot_preview(request: FeatureSnapshotPreviewRequest):
    try:
        from src.data.feature_snapshot import select_point_in_time_records
        snapshot = select_point_in_time_records(
            request.records, as_of=request.as_of,
            identity_fields=request.identity_fields,
        )
        return {
            "snapshot": snapshot,
            "read_only": True,
            "persistence": "disabled",
            "future_records_used": False,
            "imputation_performed": False,
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"feature snapshot preview unavailable: {type(exc).__name__}")



class ResearchBacktestPreviewRequest(BaseModel):
    bars: list[dict]
    signals: list[dict]
    initial_nav: float = 1000000.0
    fee_bps: float = 0.0
    slippage_bps: float = 0.0
    impact_bps: float = 0.0
    price_basis: str = "raw"
    adjustment_method: str | None = None
    adjustment_source_reference: str | None = None
    periods_per_year: float = 252.0
    benchmark_returns: list[float] | None = None


@app.post("/backtest/research-preview")
def research_backtest_preview(request: ResearchBacktestPreviewRequest):
    """Run an in-memory next-bar research simulation; never submits orders."""
    try:
        from src.backtesting.engine import run_research_backtest
        from src.backtesting.report import build_backtest_report
        result = run_research_backtest(
            request.bars, request.signals,
            initial_nav=request.initial_nav,
            fee_bps=request.fee_bps,
            slippage_bps=request.slippage_bps,
            impact_bps=request.impact_bps,
            price_basis=request.price_basis,
            adjustment_method=request.adjustment_method,
            adjustment_source_reference=request.adjustment_source_reference,
            periods_per_year=request.periods_per_year,
        )
        report = build_backtest_report(result, benchmark_returns=request.benchmark_returns)
        return {
            "backtest": result,
            "report": report,
            "persistence": "disabled",
            "order_submission": False,
            "brokerage_connection": False,
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"research backtest unavailable: {type(exc).__name__}")



class PortfolioResearchRiskRequest(BaseModel):
    returns: dict[str, list[float]]
    weights: dict[str, float] | None = None
    risk_budgets: dict[str, float] | None = None
    shrinkage: float = 0.1
    min_weight: float = 0.0
    max_weight: float = 1.0
    max_iterations: int = 10000
    tolerance: float = 0.000001
    step: float = 0.05
    groups: dict[str, str] | None = None
    group_caps: dict[str, float] | None = None
    max_asset_weight: float = 1.0
    scenarios: dict[str, dict[str, float]] | None = None
    portfolio_value: float = 1000000.0


@app.post("/portfolio/research-risk-preview")
def portfolio_research_risk_preview(request: PortfolioResearchRiskRequest):
    """Estimate covariance, risk budgets and deterministic stresses in memory."""
    try:
        from src.portfolio.research_risk import (
            estimate_covariance, portfolio_risk_contributions,
            run_portfolio_stress_scenarios, solve_risk_budget_weights,
            validate_portfolio_constraints,
        )
        covariance = estimate_covariance(request.returns, shrinkage=request.shrinkage)
        allocation = None
        contributions = None
        constraints = None
        stress = None
        if request.risk_budgets is not None:
            allocation = solve_risk_budget_weights(
                covariance, request.risk_budgets,
                min_weight=request.min_weight, max_weight=request.max_weight,
                max_iterations=request.max_iterations,
                tolerance=request.tolerance, step=request.step,
            )
        selected_weights = request.weights or (allocation["weights"] if allocation else None)
        if selected_weights is not None:
            contributions = portfolio_risk_contributions(selected_weights, covariance)
            constraints = validate_portfolio_constraints(
                selected_weights, groups=request.groups,
                group_caps=request.group_caps, max_weight=request.max_asset_weight,
            )
            if request.scenarios is not None:
                stress = run_portfolio_stress_scenarios(
                    selected_weights, request.scenarios, request.portfolio_value
                )
        return {
            "covariance": covariance,
            "risk_budget_allocation": allocation,
            "risk_contributions": contributions,
            "constraint_validation": constraints,
            "stress_scenarios": stress,
            "read_only": True,
            "persistence": "disabled",
            "order_submission": False,
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"portfolio risk preview unavailable: {type(exc).__name__}")



class StrategyResearchPreviewRequest(BaseModel):
    signals: list[dict]
    universe: list[str]
    cash_instrument_id: str = "CASH"
    entry_threshold: float = 0.65
    exit_threshold: float = 0.45
    max_positions: int = 10
    max_weight: float = 1.0
    as_of: str | None = None
    period_returns: list[dict] | None = None


@app.post("/strategy/research-preview")
def strategy_research_preview(request: StrategyResearchPreviewRequest):
    """Build long-only strategy weights and optional attribution in memory."""
    try:
        from src.strategy.rules import build_strategy_weight_snapshots
        from src.strategy.adapter import to_backtest_signals
        from src.strategy.attribution import attribute_strategy_returns
        strategy = build_strategy_weight_snapshots(
            request.signals,
            universe=request.universe,
            cash_instrument_id=request.cash_instrument_id,
            entry_threshold=request.entry_threshold,
            exit_threshold=request.exit_threshold,
            max_positions=request.max_positions,
            max_weight=request.max_weight,
            as_of=request.as_of,
        )
        adapter = to_backtest_signals(strategy["snapshots"])
        attribution = None
        if request.period_returns is not None:
            attribution = attribute_strategy_returns(
                strategy["snapshots"], request.period_returns,
            )
        return {
            "strategy": strategy,
            "backtest_adapter": adapter,
            "attribution": attribution,
            "persistence": "disabled",
            "order_submission": False,
            "brokerage_connection": False,
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"strategy research preview unavailable: {type(exc).__name__}")



class VirtualPaperSimulationRequest(BaseModel):
    starting_cash: float
    currency: str
    ledger_id: str | None = None
    target_weights: dict[str, float]
    next_bar_prices: dict[str, float]
    signal_at: str
    execution_at: str
    fee_bps: float = 0.0
    slippage_bps: float = 0.0
    max_position_weight: float = 1.0
    min_cash_weight: float = 0.0
    max_turnover: float = 2.0


@app.post("/paper-trading/virtual-simulation")
def virtual_paper_simulation(request: VirtualPaperSimulationRequest):
    """Run one ephemeral virtual rebalance; no persistence or external order interface."""
    try:
        from src.paper_trading.ledger import VirtualPortfolioLedger
        from src.paper_trading.fill_simulator import simulate_virtual_rebalance
        from src.paper_trading.reconciliation import reconcile_virtual_ledger
        ledger = VirtualPortfolioLedger(
            starting_cash=request.starting_cash,
            currency=request.currency,
            ledger_id=request.ledger_id,
        )
        result = simulate_virtual_rebalance(
            ledger,
            target_weights=request.target_weights,
            next_bar_prices=request.next_bar_prices,
            signal_at=request.signal_at,
            execution_at=request.execution_at,
            fee_bps=request.fee_bps,
            slippage_bps=request.slippage_bps,
            max_position_weight=request.max_position_weight,
            min_cash_weight=request.min_cash_weight,
            max_turnover=request.max_turnover,
        )
        return {
            "simulation": result,
            "reconciliation": reconcile_virtual_ledger(ledger),
            "persistence": "disabled",
            "external_account_access": False,
            "real_order_submission": False,
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"virtual paper simulation unavailable: {type(exc).__name__}")



class ObservabilityPreviewRequest(BaseModel):
    components: dict
    required_components: list[str]
    metric_values: dict[str, float] = Field(default_factory=dict)
    alert_rules: list[dict] = Field(default_factory=list)
    event_name: str = "observability.preview"
    component: str = "observability"
    severity: str = "INFO"
    event_status: str = "evaluated"
    details: dict = Field(default_factory=dict)
    tags: dict = Field(default_factory=dict)


@app.post("/observability/preview")
def observability_preview(request: ObservabilityPreviewRequest):
    try:
        from src.observability.events import build_operational_event
        from src.observability.health import evaluate_component_readiness
        from src.observability.alerts import evaluate_alert_rules
        readiness = evaluate_component_readiness(
            request.components,
            required_components=request.required_components,
        )
        alerts = evaluate_alert_rules(request.metric_values, request.alert_rules)
        event = build_operational_event(
            event_name=request.event_name,
            component=request.component,
            severity=request.severity,
            status=request.event_status,
            details=request.details,
            tags=request.tags,
        )
        return {
            "readiness": readiness,
            "alerts": alerts,
            "event": event,
            "persistence": "disabled",
            "notification_delivery": "disabled",
            "live_probe_performed": False,
        }
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"observability preview unavailable: {type(exc).__name__}")



from src.observability.metrics import InMemoryMetricsRegistry as _InMemoryMetricsRegistry
_OBSERVABILITY_METRICS = _InMemoryMetricsRegistry(max_series=5000)


class MetricRecordRequest(BaseModel):
    metric_type: str
    name: str
    value: float
    labels: dict[str, str] = Field(default_factory=dict)


@app.post("/observability/metrics/record")
def record_observability_metric(request: MetricRecordRequest):
    try:
        if request.metric_type == "counter":
            value = _OBSERVABILITY_METRICS.increment(request.name, request.value, labels=request.labels)
        elif request.metric_type == "gauge":
            value = _OBSERVABILITY_METRICS.set_gauge(request.name, request.value, labels=request.labels)
        elif request.metric_type == "histogram":
            value = _OBSERVABILITY_METRICS.observe(request.name, request.value, labels=request.labels)
        else:
            raise ValueError("metric_type must be counter, gauge or histogram")
        return {"status": "recorded_in_memory", "value": value, "persistence": "disabled"}
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/observability/metrics")
def observability_metrics():
    return {
        "metrics": _OBSERVABILITY_METRICS.snapshot(),
        "persistence": "disabled",
        "durability": "process_local_not_persisted",
    }



from src.security.api_security import (
    InMemoryRateLimiter,
    build_security_status,
    parse_cors_origins,
    request_content_length_gate,
    security_headers,
)

_API_RATE_LIMITER = InMemoryRateLimiter(max_requests=120, window_seconds=60.0, max_clients=2048)
_API_MAX_BODY_BYTES = 2_000_000
_API_CORS_ORIGINS = parse_cors_origins(os.environ.get("BEHZAD_AI_CORS_ORIGINS"))
if _API_CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_API_CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Lifecycle-Approval-Token", "X-Request-ID"],
        max_age=600,
    )


@app.middleware("http")
async def api_security_middleware(request: Request, call_next):
    try:
        size_gate = request_content_length_gate(
            request.headers.get("content-length"),
            max_bytes=_API_MAX_BODY_BYTES,
        )
    except ValueError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)
    if not size_gate["allowed"]:
        return JSONResponse(
            {"detail": "request body exceeds configured size limit"},
            status_code=413,
        )
    identity = request.client.host if request.client else "unknown"
    rate = _API_RATE_LIMITER.allow(identity)
    if not rate["allowed"]:
        return JSONResponse(
            {"detail": "API rate limit exceeded"},
            status_code=429,
            headers={"Retry-After": str(max(1, int(rate["retry_after_seconds"] + 0.999)))},
        )
    request_id = secrets.token_hex(16)
    request.state.request_id = request_id
    response = await call_next(request)
    for name, value in security_headers(
        request_is_https=request.url.scheme == "https"
    ).items():
        response.headers[name] = value
    response.headers["X-Request-ID"] = request_id
    response.headers["X-RateLimit-Limit"] = str(_API_RATE_LIMITER.max_requests)
    response.headers["X-RateLimit-Remaining"] = str(rate["remaining"])
    return response


@app.get("/security/status")
def api_security_status():
    return build_security_status(
        max_requests=_API_RATE_LIMITER.max_requests,
        window_seconds=_API_RATE_LIMITER.window_seconds,
        max_body_bytes=_API_MAX_BODY_BYTES,
        cors_origins=_API_CORS_ORIGINS,
    )
