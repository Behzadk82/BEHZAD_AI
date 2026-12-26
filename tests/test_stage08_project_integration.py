import json
import sqlite3
from datetime import datetime, timedelta, timezone
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from src.core.database import Database
from src.quant_ai_sentiment.service import QuantAISentimentService
from src.ai_ecosystem.project_integration import (
    Stage08ProjectIntegration, AwaitingSourceData, Stage08IntegrationError
)
from src.ai_ecosystem.project_dashboard import dashboard_snapshot


class MeanRegressor:
    def fit(self, X, y):
        self.mean = sum(y) / len(y)
        return self
    def predict(self, X):
        return [self.mean for _ in X]


def make_integration(tmp_path):
    db_path = tmp_path / 'central.sqlite3'
    conn = sqlite3.connect(db_path)
    conn.executescript("""
    CREATE TABLE market_observations (
      observation_id TEXT PRIMARY KEY, instrument_id TEXT NOT NULL,
      observation_type TEXT NOT NULL, observed_at TEXT, fetched_at TEXT NOT NULL,
      source_id TEXT NOT NULL, payload_json TEXT NOT NULL, payload_hash TEXT NOT NULL
    );
    CREATE TABLE quant_ai_sentiment_artifacts (
      artifact_id TEXT PRIMARY KEY, domain TEXT NOT NULL, subject_key TEXT NOT NULL,
      artifact_type TEXT NOT NULL, data_hash TEXT NOT NULL, payload_json TEXT NOT NULL,
      created_at TEXT NOT NULL, UNIQUE(domain,subject_key,artifact_type,data_hash)
    );
    """)
    for i in range(40):
        payload = {'close': 100+i, 'volume': 1000+i*10, 'target': 101+i}
        conn.execute('INSERT INTO market_observations VALUES(?,?,?,?,?,?,?,?)',
            (f'o{i}', 'INS-1', 'daily_bar', (datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(days=i)).isoformat(),
             (datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(days=i,seconds=1)).isoformat(), 'SRC-REAL-TEST',
             json.dumps(payload), f'h{i}'))
    conn.commit(); conn.close()
    db = Database(db_path)
    service = QuantAISentimentService(db=db)
    obj = Stage08ProjectIntegration(database_path=db_path, project_root=tmp_path)
    obj.service = service
    return obj, db_path


def test_train_from_market_observations_passes_purged_gap(tmp_path):
    obj, _ = make_integration(tmp_path)
    result = obj.train_from_market_observations(
        MeanRegressor(),
        instrument_id="INS-1",
        observation_type="daily_bar",
        feature_keys=["close", "volume"],
        target_key="target",
        model_name="gap-model",
        test_fraction=0.25,
        gap=2,
        min_rows=30,
    )
    assert result["split"]["gap"] == 2
    assert result["split"]["gap_indices"]
    assert max(result["split"]["train_indices"]) < min(result["split"]["test_indices"])


def test_source_inventory_reads_central_observations(tmp_path):
    obj, _ = make_integration(tmp_path)
    out = obj.source_inventory()
    assert out['observation_count'] == 40
    assert out['source_group_count'] == 1


def test_explicit_field_mapping_loads_chronological_data(tmp_path):
    obj, _ = make_integration(tmp_path)
    data = obj.load_market_dataset(instrument_id='INS-1', observation_type='daily_bar',
        feature_keys=['close','volume'], target_key='target', min_rows=30)
    assert len(data['X']) == 40
    assert data['feature_names'] == ['close','volume']
    assert len(data['dataset_hash']) == 64
    assert data['source_ids'] == ['SRC-REAL-TEST']


def test_missing_fields_are_not_silently_dropped(tmp_path):
    obj, _ = make_integration(tmp_path)
    with pytest.raises(Stage08IntegrationError):
        obj.load_market_dataset(instrument_id='INS-1', observation_type='daily_bar',
            feature_keys=['not_a_real_field'], target_key='target', min_rows=5)


def test_insufficient_source_rows_is_awaiting_source(tmp_path):
    obj, _ = make_integration(tmp_path)
    with pytest.raises(AwaitingSourceData):
        obj.load_market_dataset(instrument_id='INS-404', observation_type='daily_bar',
            feature_keys=['close'], target_key='target', min_rows=5)


def test_training_persists_model_and_metrics_to_central_db(tmp_path):
    obj, _ = make_integration(tmp_path)
    out = obj.train_from_market_observations(MeanRegressor(), instrument_id='INS-1',
        observation_type='daily_bar', feature_keys=['close','volume'], target_key='target',
        model_name='stage08_test_mean', min_rows=30, test_fraction=.2)
    assert out['status'] == 'chronological_holdout_evaluated'
    assert out['split']['leakage_guard'] is True
    assert out['artifact']['sha256']
    history = obj.model_history('stage08_test_mean')
    assert len(history) == 1
    artifact = obj.load_trusted_model_artifact(out['artifact']['path'], out['artifact']['sha256'])
    assert artifact.predict([[1,2]]) == [116.5]
    snap = dashboard_snapshot(obj)
    assert snap['model_count'] == 1
    assert snap['models'][0]['modelId'] == 'stage08_test_mean'


def test_monitoring_is_persisted_to_central_db(tmp_path):
    obj, _ = make_integration(tmp_path)
    out = obj.record_monitoring('stage08_test_mean', {'rmse':1.0}, {'rmse':1.5},
        metric_directions={'rmse':'lower'}, thresholds={'rmse':0.2})
    assert out['assessment']['alert_count'] == 1
    assert len(obj.service.history('ai','stage08_test_mean')) == 1


def test_multiple_sources_require_explicit_source_selection(tmp_path):
    obj, db_path = make_integration(tmp_path)
    conn = sqlite3.connect(db_path)
    conn.execute('INSERT INTO market_observations VALUES(?,?,?,?,?,?,?,?)',
        ('other-source-row', 'INS-1', 'daily_bar', '2026-03-01T00:00:00+00:00',
         '2026-03-01T00:00:01+00:00', 'SRC-SECOND',
         json.dumps({'close':150,'volume':2000,'target':151}), 'other-hash'))
    conn.commit(); conn.close()
    with pytest.raises(Stage08IntegrationError, match='Multiple source_id'):
        obj.load_market_dataset(instrument_id='INS-1', observation_type='daily_bar',
            feature_keys=['close','volume'], target_key='target', min_rows=5)
    data = obj.load_market_dataset(instrument_id='INS-1', observation_type='daily_bar',
        feature_keys=['close','volume'], target_key='target', source_id='SRC-REAL-TEST', min_rows=30)
    assert len(data['X']) == 40
