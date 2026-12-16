"""Read-only dashboard data adapter backed by the central AI artifact registry."""
from __future__ import annotations
import json
from .project_integration import Stage08ProjectIntegration


def dashboard_snapshot(integration: Stage08ProjectIntegration | None = None, limit: int = 200):
    integration = integration or Stage08ProjectIntegration()
    integration._require_tables()
    rows = integration.db.execute("""
        SELECT artifact_id, subject_key, payload_json, created_at
        FROM quant_ai_sentiment_artifacts
        WHERE domain='ai' AND artifact_type='ml_model_run'
        ORDER BY created_at DESC LIMIT ?
    """, (int(limit),))
    monitoring_rows = integration.db.execute("""
        SELECT subject_key, payload_json, created_at
        FROM quant_ai_sentiment_artifacts
        WHERE domain='ai' AND artifact_type='ml_monitoring'
        ORDER BY created_at DESC, artifact_id DESC
    """)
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

    models = []
    for row in rows:
        payload = json.loads(row['payload_json'])
        metrics = payload.get('metrics', {})
        model_name = str(payload.get('model_name', row['subject_key']))
        monitoring = latest_monitoring.get(model_name, {})
        models.append({
            'modelId': model_name,
            'version': payload.get('model_version', 'unknown'),
            'status': payload.get('status', 'recorded'),
            'metrics': metrics,
            'alerts': monitoring.get('alerts', []),
            'lastEvaluatedAt': row['created_at'],
            'lastMonitoredAt': monitoring.get('observed_at'),
            'runId': payload.get('run_id'),
            'datasetHash': payload.get('dataset', {}).get('dataset_hash'),
        })
    return {'models': models, 'model_count': len(models),
            'source': 'central_sqlite_quant_ai_sentiment_artifacts',
            'persistence': 'central_database'}
