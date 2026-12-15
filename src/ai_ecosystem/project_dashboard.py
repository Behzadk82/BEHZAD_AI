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
    models = []
    for row in rows:
        payload = json.loads(row['payload_json'])
        metrics = payload.get('metrics', {})
        models.append({
            'modelId': payload.get('model_name', row['subject_key']),
            'version': payload.get('model_version', 'unknown'),
            'status': payload.get('status', 'recorded'),
            'metrics': metrics,
            'alerts': [],
            'lastEvaluatedAt': row['created_at'],
            'runId': payload.get('run_id'),
            'datasetHash': payload.get('dataset', {}).get('dataset_hash'),
        })
    return {'models': models, 'model_count': len(models),
            'source': 'central_sqlite_quant_ai_sentiment_artifacts',
            'persistence': 'central_database'}
