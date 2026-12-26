"""Persistent research-model release gates, promotion and rollback.

All state is append-only through the existing central artifact service. This
module does not create a database, apply migrations, or enable live trading.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
from datetime import datetime, timezone
from typing import Any


class ModelLifecycleError(RuntimeError):
    pass


def _finite_metric(metrics: dict, name: str) -> float:
    value = metrics.get(name)
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite numeric metric")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite numeric metric") from exc
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return number


def evaluate_candidate_release(
    candidate: dict[str, Any],
    baseline: dict[str, Any],
    *,
    source_authorized: bool,
    metric: str = "rmse",
    minimum_test_samples: int = 20,
    maximum_relative_degradation: float = 0.0,
    metric_direction: str = "lower_is_better",
) -> dict[str, Any]:
    """Evaluate a candidate against a same-dataset chronological baseline."""
    if not isinstance(candidate, dict) or not isinstance(baseline, dict):
        raise ValueError("candidate and baseline must be model-run mappings")
    if not isinstance(source_authorized, bool):
        raise ValueError("source_authorized must be explicitly true or false")
    if isinstance(minimum_test_samples, bool) or not isinstance(minimum_test_samples, int) or minimum_test_samples < 1:
        raise ValueError("minimum_test_samples must be a positive integer")
    if isinstance(maximum_relative_degradation, bool):
        raise ValueError("maximum_relative_degradation must be finite and non-negative")
    try:
        tolerance = float(maximum_relative_degradation)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("maximum_relative_degradation must be finite and non-negative") from exc
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("maximum_relative_degradation must be finite and non-negative")
    if metric_direction not in {"lower_is_better", "higher_is_better"}:
        raise ValueError("metric_direction must be lower_is_better or higher_is_better")

    reasons: list[str] = []
    candidate_split = candidate.get("split") or {}
    baseline_split = baseline.get("split") or {}
    candidate_data = candidate.get("dataset") or {}
    baseline_data = baseline.get("dataset") or {}
    artifact = candidate.get("artifact") or {}

    if candidate.get("status") != "chronological_holdout_evaluated":
        reasons.append("candidate_not_chronologically_evaluated")
    if candidate_split.get("leakage_guard") is not True:
        reasons.append("candidate_leakage_guard_not_passed")
    if baseline_split.get("leakage_guard") is not True:
        reasons.append("baseline_leakage_guard_not_passed")
    horizon = candidate_data.get("target_horizon_bars")
    baseline_horizon = baseline_data.get("target_horizon_bars")
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1:
        reasons.append("candidate_target_horizon_missing_or_invalid")
    if baseline_horizon != horizon:
        reasons.append("candidate_and_baseline_target_horizon_mismatch")
    for label, split, target_horizon in (
        ("candidate", candidate_split, horizon),
        ("baseline", baseline_split, baseline_horizon),
    ):
        gap = split.get("gap")
        if isinstance(gap, bool) or not isinstance(gap, int) or gap < 0:
            reasons.append(f"{label}_purge_gap_invalid")
        elif isinstance(target_horizon, int) and not isinstance(target_horizon, bool) and target_horizon > gap:
            reasons.append(f"{label}_purge_gap_below_target_horizon")

    test_indices = candidate_split.get("test_indices")
    if not isinstance(test_indices, list) or len(test_indices) < minimum_test_samples:
        reasons.append("candidate_test_sample_count_below_minimum")
    if candidate_data.get("dataset_hash") != baseline_data.get("dataset_hash"):
        reasons.append("candidate_and_baseline_dataset_hash_mismatch")
    baseline_test_indices = baseline_split.get("test_indices")
    if not isinstance(baseline_test_indices, list) or (
        isinstance(test_indices, list) and baseline_test_indices != test_indices
    ):
        reasons.append("candidate_and_baseline_test_window_mismatch")
    if baseline.get("status") != "chronological_holdout_evaluated":
        reasons.append("baseline_not_chronologically_evaluated")
    if candidate.get("task") != baseline.get("task"):
        reasons.append("candidate_and_baseline_task_mismatch")
    digest = candidate_data.get("dataset_hash")
    if not isinstance(digest, str) or len(digest) != 64 or any(
        char not in "0123456789abcdefABCDEF" for char in digest
    ):
        reasons.append("candidate_dataset_hash_missing_or_invalid")

    candidate_metrics = candidate.get("metrics")
    baseline_metrics = baseline.get("metrics")
    if not isinstance(candidate_metrics, dict) or not isinstance(baseline_metrics, dict):
        reasons.append("evaluation_metrics_missing")
        candidate_value = baseline_value = None
    else:
        try:
            candidate_value = _finite_metric(candidate_metrics, metric)
            baseline_value = _finite_metric(baseline_metrics, metric)
        except ValueError:
            reasons.append(f"required_metric_{metric}_invalid_or_missing")
            candidate_value = baseline_value = None

    relative_change = None
    if candidate_value is not None and baseline_value is not None:
        relative_change = (
            0.0 if baseline_value == 0 and candidate_value == 0
            else None if baseline_value == 0
            else (candidate_value - baseline_value) / baseline_value
        )
        degraded = (
            candidate_value > baseline_value
            if metric_direction == "lower_is_better"
            else candidate_value < baseline_value
        )
        denominator_zero_degraded = (
            metric_direction == "lower_is_better"
            and baseline_value == 0 and candidate_value > 0
        )
        if denominator_zero_degraded or (
            relative_change is not None
            and ((relative_change > tolerance) if metric_direction == "lower_is_better"
                 else (relative_change < -tolerance))
        ):
            reasons.append("candidate_does_not_meet_baseline_metric_tolerance")

    if not source_authorized:
        reasons.append("source_authorization_and_semantics_not_accepted")
    checksum = artifact.get("sha256") if isinstance(artifact, dict) else None
    if not isinstance(checksum, str) or len(checksum) != 64 or any(
        char not in "0123456789abcdefABCDEF" for char in checksum
    ):
        reasons.append("candidate_artifact_checksum_missing")

    return {
        "status": "PASS" if not reasons else "BLOCKED",
        "metric": metric,
        "metric_direction": metric_direction,
        "candidate_metric": candidate_value,
        "baseline_metric": baseline_value,
        "relative_metric_change": relative_change,
        "maximum_relative_degradation": tolerance,
        "minimum_test_samples": minimum_test_samples,
        "observed_test_samples": len(test_indices) if isinstance(test_indices, list) else 0,
        "source_authorized": source_authorized,
        "reasons": reasons,
        "promotion_allowed": not reasons,
        "scope": "research_serving_only_no_real_order_execution",
    }


class PersistentModelLifecycle:
    """Append-only model lifecycle records using the existing central service."""

    def __init__(self, integration):
        if not hasattr(integration, "service") or not hasattr(integration, "artifact_dir"):
            raise TypeError("integration must be a Stage08ProjectIntegration-compatible object")
        self.integration = integration
        self.service = integration.service

    def _history(self, model_name: str) -> list[dict]:
        return self.service.history("ai", model_name, limit=500)

    def _run(self, model_name: str, run_id: str) -> dict:
        for item in self._history(model_name):
            payload = item.get("payload", {})
            if item.get("artifact_type") == "ml_model_run" and payload.get("run_id") == run_id:
                return payload
        raise KeyError(f"model run not found: {run_id}")

    def _events(self, model_name: str) -> list[dict]:
        events = [
            item.get("payload", {})
            for item in self._history(model_name)
            if item.get("artifact_type") == "ml_model_lifecycle"
        ]
        return sorted(events, key=lambda event: event.get("event_at", ""))

    def _active_event(self, model_name: str) -> dict | None:
        events = self._events(model_name)
        active_events = [
            event for event in events
            if event.get("event_type") in {"promoted", "rolled_back"}
        ]
        return active_events[-1] if active_events else None

    def _verify_artifact(self, run: dict) -> dict:
        artifact = run.get("artifact") or {}
        relative = artifact.get("path")
        expected = artifact.get("sha256")
        if not isinstance(relative, str) or not isinstance(expected, str) or len(expected) != 64:
            raise ModelLifecycleError("model artifact path/checksum is missing")
        root = Path(self.integration.artifact_dir).resolve()
        path = (Path(self.integration.project_root) / relative).resolve()
        if root not in path.parents or not path.is_file():
            raise ModelLifecycleError("model artifact is missing or outside models/stage08")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest.lower() != expected.lower():
            raise ModelLifecycleError("model artifact checksum mismatch")
        return {"path": relative, "sha256": digest}

    def assess(
        self, model_name: str, candidate_run_id: str, baseline_run_id: str,
        *, source_authorized: bool, metric: str = "rmse",
        minimum_test_samples: int = 20,
        maximum_relative_degradation: float = 0.0,
        metric_direction: str = "lower_is_better",
    ) -> dict:
        candidate = self._run(model_name, candidate_run_id)
        baseline = self._run(model_name, baseline_run_id)
        gate = evaluate_candidate_release(
            candidate, baseline, source_authorized=source_authorized,
            metric=metric, minimum_test_samples=minimum_test_samples,
            maximum_relative_degradation=maximum_relative_degradation,
            metric_direction=metric_direction,
        )
        if gate["promotion_allowed"]:
            try:
                gate["verified_artifact"] = self._verify_artifact(candidate)
            except ModelLifecycleError as exc:
                gate["promotion_allowed"] = False
                gate["status"] = "BLOCKED"
                gate["reasons"].append(str(exc))
        event = {
            "event_type": "candidate_assessed",
            "model_name": model_name,
            "candidate_run_id": candidate_run_id,
            "baseline_run_id": baseline_run_id,
            "release_gate": gate,
            "event_at": datetime.now(timezone.utc).isoformat(),
        }
        self.service.save("ai", model_name, "ml_model_lifecycle", event)
        return event

    def promote(
        self, model_name: str, candidate_run_id: str, baseline_run_id: str,
        *, source_authorized: bool, approved: bool = False,
        metric: str = "rmse", minimum_test_samples: int = 20,
        maximum_relative_degradation: float = 0.0,
        metric_direction: str = "lower_is_better",
    ) -> dict:
        if approved is not True:
            raise PermissionError("explicit operator approval is required for research-model promotion")
        assessment = self.assess(
            model_name, candidate_run_id, baseline_run_id,
            source_authorized=source_authorized, metric=metric,
            minimum_test_samples=minimum_test_samples,
            maximum_relative_degradation=maximum_relative_degradation,
            metric_direction=metric_direction,
        )
        gate = assessment["release_gate"]
        if not gate["promotion_allowed"]:
            raise ModelLifecycleError("candidate is blocked: " + ", ".join(gate["reasons"]))
        previous = self._active_event(model_name)
        previous_run_id = previous.get("active_run_id") if previous else None
        event = {
            "event_type": "promoted",
            "model_name": model_name,
            "active_run_id": candidate_run_id,
            "previous_active_run_id": previous_run_id,
            "baseline_run_id": baseline_run_id,
            "release_gate": gate,
            "status": "champion_for_research_serving",
            "order_execution": False,
            "event_at": datetime.now(timezone.utc).isoformat(),
        }
        self.service.save("ai", model_name, "ml_model_lifecycle", event)
        return event

    def rollback(self, model_name: str, *, target_run_id: str | None = None, approved: bool = False) -> dict:
        if approved is not True:
            raise PermissionError("explicit operator approval is required for research-model rollback")
        events = self._events(model_name)
        current = self._active_event(model_name)
        if not current or not current.get("active_run_id"):
            raise ModelLifecycleError("no active research model is available to roll back")
        target = target_run_id or current.get("previous_active_run_id")
        if not target or target == current.get("active_run_id"):
            raise ModelLifecycleError("no valid previous research model is available")
        promoted_ids = {
            event.get("active_run_id") for event in events
            if event.get("event_type") in {"promoted", "rolled_back"}
        }
        if target not in promoted_ids:
            raise ModelLifecycleError("rollback target was not previously promoted")
        self._run(model_name, target)
        self._verify_artifact(self._run(model_name, target))
        event = {
            "event_type": "rolled_back",
            "model_name": model_name,
            "active_run_id": target,
            "previous_active_run_id": current.get("active_run_id"),
            "status": "rolled_back_for_research_serving",
            "order_execution": False,
            "event_at": datetime.now(timezone.utc).isoformat(),
        }
        self.service.save("ai", model_name, "ml_model_lifecycle", event)
        return event

    def status(self, model_name: str) -> dict:
        events = self._events(model_name)
        active = self._active_event(model_name)
        runs = [
            item.get("payload", {})
            for item in self._history(model_name)
            if item.get("artifact_type") == "ml_model_run"
        ]
        return {
            "model_name": model_name,
            "active_run_id": active.get("active_run_id") if active else None,
            "lifecycle_status": active.get("status", "no_research_champion") if active else "no_research_champion",
            "run_count": len(runs),
            "event_count": len(events),
            "recent_events": events[-20:],
            "order_execution": False,
            "persistence": "existing_central_sqlite_artifact_service",
        }


__all__ = ["ModelLifecycleError", "PersistentModelLifecycle", "evaluate_candidate_release"]
