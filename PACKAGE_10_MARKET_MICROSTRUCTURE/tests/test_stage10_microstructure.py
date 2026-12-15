import json
from pathlib import Path
import tempfile
import pytest
from src.market_intelligence import microstructure as m
from src.market_intelligence.service import MarketIntelligenceService
from src.core.database import Database

BIDS = [(99, 10), (98, 20), (97, 30)]
ASKS = [(101, 12), (102, 18), (103, 25)]


def test_full_liquidity_and_order_flow_outputs():
    report = m.liquidity_summary(BIDS, ASKS, levels=2)
    assert report['best_bid'] == 99 and report['best_ask'] == 101
    assert report['bid_depth'] == 30 and report['ask_depth'] == 30
    flow = m.order_flow_summary([
        {'price': 100, 'quantity': 8, 'side': 'buy'},
        {'price': 101, 'quantity': 2, 'side': 'sell'},
        {'price': 100, 'quantity': 1},
    ])
    assert flow['imbalance'] == pytest.approx(.6)
    assert flow['classification_coverage'] == pytest.approx(10/11)


def test_duration_weighted_twap():
    obs = [
        {'timestamp': '2026-01-01T00:00:00+00:00', 'price': 100},
        {'timestamp': '2026-01-01T00:00:10+00:00', 'price': 110},
    ]
    result = m.time_weighted_twap(obs, '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:20+00:00')
    assert result['twap'] == pytest.approx(105)
    assert result['duration_seconds'] == 20
    assert result['method'] == 'piecewise_constant_duration_weighted'


def test_twap_requires_timezone_and_start_observation():
    with pytest.raises(ValueError):
        m.time_weighted_twap([{'timestamp':'2026-01-01T00:00:01+00:00','price':1}],
                             '2026-01-01T00:00:00+00:00','2026-01-01T00:00:02+00:00')
    with pytest.raises(ValueError):
        m.time_weighted_twap([{'timestamp':'2026-01-01T00:00:00','price':1}],
                             '2026-01-01T00:00:00+00:00','2026-01-01T00:00:02+00:00')


def test_book_rejects_duplicate_or_unsorted_prices():
    with pytest.raises(ValueError):
        m.validate_order_book([(99, 1), (99, 2)], ASKS)
    with pytest.raises(ValueError):
        m.validate_order_book([(98, 1), (99, 2)], ASKS)


def test_central_persistence_with_provenance_and_dedup():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        schema = root / 'schema'; schema.mkdir()
        base = Path(__file__).resolve().parents[1] / 'database' / 'schema'
        for name in ('0007_market_industry_events.sql', '0019_market_microstructure_observations.sql'):
            (schema / name).write_text((base / name).read_text(encoding='utf-8'), encoding='utf-8')
        db = Database(root / 'central.sqlite3')
        db.initialize(schema)
        svc = MarketIntelligenceService(db)
        provenance = {'provider':'test-source', 'method':'official-feed', 'source_record_id':'abc-1'}
        snap = svc.save_order_book_snapshot('IR123', 'TSETMC', '2026-01-01T09:00:00+03:30', BIDS, ASKS, provenance)
        snap2 = svc.save_order_book_snapshot('IR123', 'TSETMC', '2026-01-01T09:00:00+03:30', BIDS, ASKS, provenance)
        assert snap['snapshot_id'] == snap2['snapshot_id']
        batch = svc.save_trade_batch('IR123', 'TSETMC', '2026-01-01T09:00:00+03:30', '2026-01-01T09:01:00+03:30', [
            {'timestamp':'2026-01-01T09:00:10+03:30','price':100,'quantity':2,'side':'buy'}
        ], provenance)
        run = svc.save_microstructure_calculation('IR123','liquidity_summary',
            {'spread':2},{'levels':3},provenance,snapshot_id=snap['snapshot_id'])
        assert batch['batch_id'] and run['run_id']
        rows = db.execute('SELECT COUNT(*) AS n FROM microstructure_order_book_snapshots')
        assert rows[0]['n'] == 1


def test_persistence_rejects_unattributed_or_invalid_data():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td); schema = root/'schema'; schema.mkdir()
        base = Path(__file__).resolve().parents[1]/'database'/'schema'
        for name in ('0007_market_industry_events.sql','0019_market_microstructure_observations.sql'):
            (schema/name).write_text((base/name).read_text(encoding='utf-8'),encoding='utf-8')
        svc = MarketIntelligenceService(Database(root/'db.sqlite3')); svc.initialize()
        with pytest.raises(ValueError):
            svc.save_order_book_snapshot('IR123','TSETMC','2026-01-01T09:00:00+03:30',BIDS,ASKS,{})
        with pytest.raises(ValueError):
            svc.save_order_book_snapshot('IR123','TSETMC','2026-01-01T09:00:00+03:30',[(101,1)],[(100,1)],{'provider':'x'})
