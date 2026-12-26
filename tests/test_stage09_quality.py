from pathlib import Path
from unittest.mock import patch
import hashlib,json
import pytest
from src.market_sentiment.quality import assess_observation,source_coverage_snapshot
from src.market_sentiment.service import MarketSentimentService
from src.core.database import Database


def test_survey_requires_sampling_and_fieldwork_methodology():
    r=assess_observation('survey',{'survey_name':'pulse','observed_at':'2026-12-01T00:00:00+03:30','sample_size':100,'population':'retail','results':{'bullish':.4}})
    assert r['status']=='AWAITING_METHODOLOGY' and {'questionnaire','field_start','field_end','methodology','weighting'} <= set(r['missing_fields'])


def test_survey_complete_contract():
    p={'survey_name':'pulse','observed_at':'2026-12-01T00:00:00+03:30','sample_size':100,'population':'retail','results':{'bullish':.4},'questionnaire':'Q1','field_start':'2026-11-25','field_end':'2026-11-30','methodology':'stratified random','weighting':'age and region'}
    assert assess_observation('survey',p)['accepted']


def test_fund_flow_rejects_negative_nan_and_unknown_basis():
    base={'fund_id':'F1','observed_at':'2026-12-01T00:00:00+03:30','inflow':10,'outflow':2,'currency':'IRR','unit':'million','data_basis':'cash_subscription_redemption'}
    assert assess_observation('fund_flow',base)['accepted']
    assert not assess_observation('fund_flow',{**base,'inflow':float('nan')})['accepted']
    assert not assess_observation('fund_flow',{**base,'data_basis':'guess'})['accepted']


def test_positioning_requires_participant_definition_and_coverage():
    p={'instrument_id':'X','observed_at':'2026-12-01T00:00:00+03:30','positions':{'long':10},'methodology':'weekly exchange report'}
    r=assess_observation('positioning',p)
    assert not r['accepted'] and {'participant_definition','coverage'} <= set(r['missing_fields'])


def test_earnings_call_requires_explicit_reuse_rights():
    p={'company_id':'C1','call_date':'2026-12-01','transcript':'Q&A','transcript_version':'v1','rights_confirmed':False}
    r=assess_observation('earnings_call',p)
    assert not r['accepted'] and any('rights' in x for x in r['errors'])
    assert assess_observation('earnings_call',{**p,'rights_confirmed':True})['accepted']


def test_invalid_dates_are_rejected():
    p={'fund_id':'F1','observed_at':'yesterday','inflow':1,'outflow':0,'currency':'IRR','unit':'million','data_basis':'reported_cash_flow'}
    assert not assess_observation('fund_flow',p)['accepted']


def test_coverage_snapshot_empty_sources(tmp_path):
    db=Database(tmp_path/'quality.sqlite3')
    svc=MarketSentimentService(db)
    svc.settings=type('S',(),{'project_root':Path(__file__).resolve().parents[1]})()
    svc.initialize()
    report=source_coverage_snapshot(db)
    assert report['source_count']==0 and report['technically_reachable']==0


def test_coverage_snapshot_marks_unchecked_source(tmp_path):
    db=Database(tmp_path/'quality.sqlite3')
    svc=MarketSentimentService(db)
    svc.settings=type('S',(),{'project_root':Path(__file__).resolve().parents[1]})()
    svc.initialize(); svc.register_source(name='survey-provider',source_type='survey')
    report=source_coverage_snapshot(db)
    assert report['source_count']==1 and report['sources'][0]['readiness']=='AWAITING_RIGHTS_REVIEW'
    assert report['awaiting_rights_review']==1


def test_source_coverage_distinguishes_rights_review_from_technical_check(tmp_path):
    db=Database(tmp_path/'quality.sqlite3')
    svc=MarketSentimentService(db)
    svc.settings=type('S',(),{'project_root':Path(__file__).resolve().parents[1]})()
    svc.initialize()
    sid=svc.register_source(name='licensed-news',source_type='news',url='https://example.test/feed')
    svc.update_source_rights(source_id=sid,terms_url='https://example.test/terms',
        access_basis='Publisher RSS terms and reuse rights reviewed by operator.',
        retention_policy='Retain raw text for 30 days; derived metrics long term.')
    report=source_coverage_snapshot(db)
    row=report['sources'][0]
    assert row['rights_review_complete'] is True
    assert row['readiness']=='NOT_CHECKED'


def test_observed_at_requires_explicit_timezone():
    payload = {'fund_id':'F1','observed_at':'2026-12-01','inflow':1,'outflow':0,
               'currency':'IRR','unit':'million','data_basis':'reported_cash_flow'}
    result = assess_observation('fund_flow', payload)
    assert not result['accepted']
    assert any('timezone' in error for error in result['errors'])


def test_source_coverage_uses_read_only_database_connection(tmp_path):
    db = Database(tmp_path/'readonly-quality.sqlite3')
    service = MarketSentimentService(db)
    service.settings = type('S',(),{'project_root':Path(__file__).resolve().parents[1]})()
    service.initialize()
    with patch.object(Database, 'connect', side_effect=AssertionError('write-capable connection used')):
        result = source_coverage_snapshot(db)
    assert result['source_count'] == 0


def test_stale_after_days_requires_bounded_integer(tmp_path):
    db = Database(tmp_path/'limits.sqlite3')
    service = MarketSentimentService(db)
    service.settings = type('S',(),{'project_root':Path(__file__).resolve().parents[1]})()
    service.initialize()
    for value in (True, 0, 366, 1.5):
        with pytest.raises(ValueError):
            source_coverage_snapshot(db, stale_after_days=value)
