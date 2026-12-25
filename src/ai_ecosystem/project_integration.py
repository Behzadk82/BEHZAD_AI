"""Stage 08 integration with BEHZAD_AI's central SQLite database and real market observations.

No independent database is created. Market data must be explicitly selected by
instrument_id, observation_type, feature keys and target key. Missing data is
never fabricated or silently imputed.
"""
from __future__ import annotations
import hashlib
import json
import math
import os
import pickle
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from src.core.config import load_settings
from src.core.database import Database
from src.quant_ai_sentiment.service import QuantAISentimentService
from .modeling import dataset_fingerprint
from .workflows import train_chronological


class Stage08IntegrationError(RuntimeError):
    pass


class AwaitingSourceData(Stage08IntegrationError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_path(obj: Any, path: str) -> Any:
    value = obj
    for part in str(path).split('.'):
        if isinstance(value, dict) and part in value:
            value = value[part]
        else:
            return None
    return value


def _finite(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


class Stage08ProjectIntegration:
    """Uses the existing Database gateway and QuantAISentimentService artifact store."""
    def __init__(self, database_path: str | Path | None = None, *, project_root: str | Path | None = None):
        settings = load_settings(Path(project_root) if project_root else None)
        self.project_root = settings.project_root
        self.database_path = Path(database_path).resolve() if database_path else settings.database_path
        self.db = Database(self.database_path, settings.busy_timeout_ms)
        self.artifact_dir = self.project_root / 'models' / 'stage08'
        self.service = QuantAISentimentService(db=self.db)

    def _require_tables(self) -> None:
        if not self.database_path.is_file():
            raise Stage08IntegrationError(f'Central database not found: {self.database_path}')
        rows = self.db.execute_readonly("SELECT name FROM sqlite_master WHERE type='table'")
        names = {x['name'] for x in rows}
        required = {'market_observations', 'quant_ai_sentiment_artifacts'}
        missing = sorted(required - names)
        if missing:
            raise Stage08IntegrationError('Required central tables missing: ' + ', '.join(missing) + '. Do not create a second database; verify the project migrations.')

    def source_inventory(self) -> dict[str, Any]:
        self._require_tables()
        rows = self.db.execute_readonly("""
            SELECT instrument_id, observation_type, source_id,
                   COUNT(*) AS observation_count,
                   MIN(COALESCE(observed_at, fetched_at)) AS first_seen,
                   MAX(COALESCE(observed_at, fetched_at)) AS last_seen
            FROM market_observations
            GROUP BY instrument_id, observation_type, source_id
            ORDER BY instrument_id, observation_type, source_id
        """)
        return {'database_path': str(self.database_path), 'groups': rows,
                'observation_count': sum(int(x['observation_count']) for x in rows),
                'source_group_count': len(rows), 'checked_at': _now()}

    def load_market_dataset(self, *, instrument_id: str, observation_type: str,
                            feature_keys: Sequence[str], target_key: str,
                            source_id: str | None = None, min_rows: int = 30,
                            missing_policy: str = 'reject') -> dict[str, Any]:
        """Load a strictly selected, timestamp-ordered dataset from market_observations.

        feature_keys/target_key support dotted paths inside payload_json. The
        default rejects incomplete rows; drop_rows must be explicitly requested.
        """
        self._require_tables()
        if not instrument_id or not observation_type or not feature_keys or not target_key:
            raise ValueError('instrument_id, observation_type, feature_keys and target_key are required')
        if any(not isinstance(k, str) or not k.strip() for k in feature_keys) or not isinstance(target_key, str) or not target_key.strip():
            raise ValueError('feature and target keys must be non-empty strings')
        if len(set(feature_keys)) != len(feature_keys) or target_key in feature_keys:
            raise ValueError('feature keys must be unique and separate from target key')
        if missing_policy not in {'reject', 'drop_rows'}:
            raise ValueError("missing_policy must be 'reject' or 'drop_rows'")
        rows = self.db.execute_readonly("""
            SELECT observation_id, instrument_id, observation_type, observed_at,
                   fetched_at, source_id, payload_json
            FROM market_observations
            WHERE instrument_id=? AND observation_type=?
              AND (? IS NULL OR source_id=?)
        """, (str(instrument_id), str(observation_type), source_id, source_id))
        if len(rows) < min_rows:
            raise AwaitingSourceData(f'Only {len(rows)} observations found; at least {min_rows} required for this configured training run.')
        source_set = {str(row['source_id']) for row in rows}
        if source_id is None and len(source_set) > 1:
            raise Stage08IntegrationError('Multiple source_id values are available for this instrument/observation_type; select one source_id explicitly to prevent source mixing.')
        def _time_key(row):
            raw = row['observed_at'] or row['fetched_at']
            try:
                parsed = datetime.fromisoformat(str(raw).replace('Z', '+00:00'))
            except ValueError as exc:
                raise Stage08IntegrationError(f'Invalid observation timestamp: {raw!r}') from exc
            if parsed.tzinfo is None:
                raise Stage08IntegrationError(f'Timestamp must include timezone: {raw!r}')
            return (parsed.astimezone(timezone.utc), str(row['fetched_at']), str(row['observation_id']))
        rows.sort(key=_time_key)
        X, y, kept, rejected = [], [], [], []
        timestamps, observation_ids, source_ids = [], [], []
        for row in rows:
            try:
                payload = json.loads(row['payload_json'])
            except (TypeError, json.JSONDecodeError):
                rejected.append(row['observation_id']); continue
            features = [_finite(_get_path(payload, key)) for key in feature_keys]
            target = _finite(_get_path(payload, target_key))
            if any(v is None for v in features) or target is None:
                rejected.append(row['observation_id']); continue
            X.append(features); y.append(target); kept.append(row)
            timestamps.append(row['observed_at'] or row['fetched_at'])
            observation_ids.append(row['observation_id']); source_ids.append(row['source_id'])
        if rejected and missing_policy == 'reject':
            raise Stage08IntegrationError(f'{len(rejected)} of {len(rows)} source rows have missing/non-numeric selected fields; choose a documented missing-data policy or correct source mapping. No rows were silently dropped.')
        if len(X) < min_rows:
            raise AwaitingSourceData(f'Only {len(X)} complete observations remain; at least {min_rows} required.')
        digest = dataset_fingerprint(X, y)
        return {
            'X': X, 'y': y, 'feature_names': list(feature_keys), 'target_name': target_key,
            'instrument_id': str(instrument_id), 'observation_type': str(observation_type),
            'observation_count': len(X), 'source_row_count': len(rows),
            'rejected_observation_ids': rejected, 'observation_ids': observation_ids,
            'source_ids': sorted(set(source_ids)), 'timestamps': timestamps,
            'first_observed_at': timestamps[0], 'last_observed_at': timestamps[-1],
            'dataset_hash': digest, 'missing_policy': missing_policy,
        }

    def train_from_market_observations(self, estimator, *, instrument_id: str,
            observation_type: str, feature_keys: Sequence[str], target_key: str,
            source_id: str | None = None, model_name: str, model_version: str = '1.0.0', task: str = 'regression',
            test_fraction: float = 0.2, parameters: dict | None = None,
            min_rows: int = 30, missing_policy: str = 'reject',
            random_seed: int | None = None, gap: int = 0,
            target_horizon_bars: int | None = None) -> dict[str, Any]:
        if target_horizon_bars is not None and (
            isinstance(target_horizon_bars, bool) or not isinstance(target_horizon_bars, int)
            or target_horizon_bars < 1
        ):
            raise ValueError('target_horizon_bars must be a positive integer when supplied')
        if target_horizon_bars is not None and gap < target_horizon_bars:
            raise ValueError('purge gap must be at least target_horizon_bars')
        dataset = self.load_market_dataset(instrument_id=instrument_id,
            observation_type=observation_type, feature_keys=feature_keys,
            target_key=target_key, source_id=source_id, min_rows=min_rows, missing_policy=missing_policy)
        result = train_chronological(estimator, dataset['X'], dataset['y'], task=task,
            test_fraction=test_fraction, model_name=model_name, model_version=model_version,
            feature_names=dataset['feature_names'], parameters=parameters or {}, gap=gap,
            random_seed=random_seed,
            environment={'python': __import__('sys').version, 'platform': __import__('platform').platform()},
            limitations=['Training data selected from central market_observations table.',
                         'Target semantics are operator-defined; no future target is inferred.',
                         'Chronological holdout only; production approval requires independent OOS review.'])
        run_id = str(uuid.uuid4())
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        artifact_path = self.artifact_dir / f'{run_id}.pkl'
        temporary = artifact_path.with_suffix('.pkl.tmp')
        try:
            with temporary.open('wb') as stream:
                pickle.dump(estimator, stream, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(temporary, artifact_path)
            digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
            record = {
                'run_id': run_id, 'model_name': model_name, 'model_version': model_version,
                'task': task, 'model_card': result['model_card'], 'split': result['split'],
                'metrics': result['metrics'], 'dataset': {k: dataset[k] for k in (
                    'instrument_id','observation_type','observation_count','source_row_count',
                    'feature_names','target_name','source_ids','first_observed_at',
                    'last_observed_at','dataset_hash','missing_policy')},
                'dataset_target_horizon_bars': target_horizon_bars,
                'dataset': {**{k: dataset[k] for k in (
                    'instrument_id','observation_type','observation_count','source_row_count',
                    'feature_names','target_name','source_ids','first_observed_at',
                    'last_observed_at','dataset_hash','missing_policy')},
                    'target_horizon_bars': target_horizon_bars},
                'artifact': {'path': str(artifact_path.relative_to(self.project_root)),
                             'sha256': digest, 'serialization': 'python_pickle_trusted_local_only'},
                'created_at': _now(), 'status': 'chronological_holdout_evaluated',
            }
            saved = self.service.save('ai', model_name, 'ml_model_run', record)
        except Exception:
            temporary.unlink(missing_ok=True)
            artifact_path.unlink(missing_ok=True)
            raise
        return {'run_id': run_id, 'registry': saved, 'metrics': result['metrics'],
                'split': result['split'], 'dataset': record['dataset'],
                'artifact': record['artifact'], 'status': record['status']}

    def load_trusted_model_artifact(self, artifact_path: str | Path, expected_sha256: str):
        """Load only trusted local artifacts after a SHA-256 integrity check."""
        path = Path(artifact_path)
        if not path.is_absolute():
            path = self.project_root / path
        path = path.resolve()
        root = self.artifact_dir.resolve()
        if root not in path.parents:
            raise Stage08IntegrationError('Model artifact must be inside models/stage08')
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected_sha256:
            raise Stage08IntegrationError('Model artifact checksum mismatch')
        with path.open('rb') as stream:
            return pickle.load(stream)

    def model_history(self, model_name: str, limit: int = 50) -> list[dict[str, Any]]:
        if not 1 <= int(limit) <= 500:
            raise ValueError('limit must be 1..500')
        return self.service.history('ai', model_name, limit=limit)

    def record_monitoring(self, model_name: str, reference_metrics: dict,
                          current_metrics: dict, *, metric_directions: dict,
                          thresholds: dict, observed_at: str | None = None) -> dict[str, Any]:
        from src.quant_ai_sentiment.ml_pipeline import monitor_model
        assessment = monitor_model(reference_metrics, current_metrics,
            metric_directions=metric_directions, thresholds=thresholds)
        payload = {'reference_metrics': reference_metrics,
            'current_metrics': current_metrics, 'assessment': assessment,
            'observed_at': observed_at or _now(), 'model_name': model_name}
        saved = self.service.save('ai', model_name, 'ml_monitoring', payload)
        return {'registry': saved, 'assessment': assessment}
