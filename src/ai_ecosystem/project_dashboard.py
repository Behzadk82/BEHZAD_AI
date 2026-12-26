"""Read-only dashboard data adapter backed by the central AI artifact registry."""
from __future__ import annotations
import json
from .project_integration import Stage08ProjectIntegration


def dashboard_snapshot(integration: Stage08ProjectIntegration | None = None, limit: int = 200):
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValueError("limit must be an integer in the range 1..500")
    integration = integration or Stage08ProjectIntegration()
    integration._require_tables()
    rows = integration.db.execute_readonly("""
        SELECT artifact_id, subject_key, payload_json, created_at
        FROM quant_ai_sentiment_artifacts
        WHERE domain='ai' AND artifact_type='ml_model_run'
        ORDER BY created_at DESC LIMIT ?
    """, (int(limit),))
    monitoring_rows = integration.db.execute_readonly("""
        SELECT current_record.subject_key, current_record.payload_json, current_record.created_at
        FROM quant_ai_sentiment_artifacts AS current_record
        WHERE current_record.domain='ai' AND current_record.artifact_type='ml_monitoring'
          AND NOT EXISTS (
              SELECT 1
              FROM quant_ai_sentiment_artifacts AS newer_record
              WHERE newer_record.domain=current_record.domain
                AND newer_record.artifact_type=current_record.artifact_type
                AND newer_record.subject_key=current_record.subject_key
                AND (
                    newer_record.created_at > current_record.created_at
                    OR (newer_record.created_at = current_record.created_at
                        AND newer_record.artifact_id > current_record.artifact_id)
                )
          )
        ORDER BY current_record.created_at DESC, current_record.artifact_id DESC
        LIMIT ?
    """, (int(limit),))
    latest_monitoring = {}
    for item in monitoring_rows:
        key = str(item['subject_key'])
        if key in latest_monitoring:
            continue
        monitoring_payload = json.loads(item['payload_json'])
        assessment = monitoring_payload.get('assessment', {})
        checks = assessment.get('checks', {})
        alerts = [
            {'type': 'metric_degradation', 'severity': 'warning', 'feature': metric}
            for metric, check in checks.items()
            if isinstance(check, dict) and check.get('status') == 'alert'
        ]
        latest_monitoring[key] = {
            'alerts': alerts,
            'observed_at': monitoring_payload.get('observed_at') or item['created_at'],
        }

    feature_monitoring_rows = integration.db.execute_readonly("""
        SELECT current_record.subject_key, current_record.payload_json, current_record.created_at
        FROM quant_ai_sentiment_artifacts AS current_record
        WHERE current_record.domain='ai' AND current_record.artifact_type='ml_feature_monitoring'
          AND NOT EXISTS (
              SELECT 1 FROM quant_ai_sentiment_artifacts AS newer_record
              WHERE newer_record.domain=current_record.domain
                AND newer_record.artifact_type=current_record.artifact_type
                AND newer_record.subject_key=current_record.subject_key
                AND (
                    newer_record.created_at > current_record.created_at
                    OR (newer_record.created_at = current_record.created_at
                        AND newer_record.artifact_id > current_record.artifact_id)
                )
          )
        ORDER BY current_record.created_at DESC, current_record.artifact_id DESC
        LIMIT ?
    """, (int(limit),))
    latest_feature_monitoring = {}
    for item in feature_monitoring_rows:
        key = str(item['subject_key'])
        payload = json.loads(item['payload_json'])
        assessment = payload.get('assessment', {})
        checks = assessment.get('checks', {})
        alerts = [
            {'type': 'feature_drift', 'severity': check.get('level', 'normal'), 'feature': name}
            for name, check in checks.items()
            if isinstance(check, dict) and check.get('level') in {'warning', 'critical'}
        ]
        latest_feature_monitoring[key] = {
            'alerts': alerts,
            'assessment': assessment,
            'observed_at': payload.get('observed_at') or item['created_at'],
        }

    lifecycle_rows = integration.db.execute_readonly("""
        SELECT subject_key, payload_json, created_at, artifact_id
        FROM quant_ai_sentiment_artifacts
        WHERE domain='ai' AND artifact_type='ml_model_lifecycle'
        ORDER BY created_at DESC, artifact_id DESC
        LIMIT ?
    """, (int(limit) * 5,))
    lifecycle_by_model = {}
    for item in lifecycle_rows:
        key = str(item["subject_key"])
        state = lifecycle_by_model.setdefault(key, {
            "active_event": None, "latest_assessment": None,
        })
        event = json.loads(item["payload_json"])
        event_type = event.get("event_type")
        if event_type in {"promoted", "rolled_back"} and state["active_event"] is None:
            state["active_event"] = event
        if event.get("release_gate") and state["latest_assessment"] is None:
            state["latest_assessment"] = event

    models = []
    for row in rows:
        payload = json.loads(row['payload_json'])
        metrics = payload.get('metrics', {})
        model_name = str(payload.get('model_name', row['subject_key']))
        monitoring = latest_monitoring.get(model_name, {})
        feature_monitoring = latest_feature_monitoring.get(model_name, {})
        lifecycle = lifecycle_by_model.get(model_name, {})
        active_event = lifecycle.get("active_event") or {}
        latest_assessment = lifecycle.get("latest_assessment") or {}
        models.append({
            'modelId': model_name,
            'version': payload.get('model_version', 'unknown'),
            'status': payload.get('status', 'recorded'),
            'metrics': metrics,
            'alerts': monitoring.get('alerts', []) + feature_monitoring.get('alerts', []),
            'lastEvaluatedAt': row['created_at'],
            'lastMonitoredAt': feature_monitoring.get('observed_at') or monitoring.get('observed_at'),
            'featureDrift': feature_monitoring.get('assessment'),
            'runId': payload.get('run_id'),
            'datasetHash': payload.get('dataset', {}).get('dataset_hash'),
            'lifecycleStatus': active_event.get('status', 'no_research_champion'),
            'isActiveResearchChampion': active_event.get('active_run_id') == payload.get('run_id'),
            'releaseGate': latest_assessment.get('release_gate'),
        })
    return {'models': models, 'model_count': len(models),
            'source': 'central_sqlite_quant_ai_sentiment_artifacts',
            'persistence': 'central_database'}
