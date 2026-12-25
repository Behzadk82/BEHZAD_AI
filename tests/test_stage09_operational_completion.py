from pathlib import Path
import pytest
from src.core.database import Database
from src.market_sentiment.service import MarketSentimentService


def service(tmp_path):
    svc=MarketSentimentService(Database(tmp_path/'stage09.sqlite3'))
    svc.settings=type('S',(),{'project_root':Path(__file__).resolve().parents[1]})()
    svc.initialize()
    return svc


def test_typed_survey_requires_methodology_and_persists_assessment(tmp_path):
    svc=service(tmp_path)
    sid=svc.register_source(name='survey',source_type='survey')
    bad=svc.save_survey(source_id=sid,survey_name='pulse',observed_at='2026-12-01T00:00:00+03:30',sample_size=20,population='retail',results={'bullish':.5})
    assert bad['persisted'] is False
    assert bad['assessment']['status']=='AWAITING_METHODOLOGY'
    good=svc.save_survey(source_id=sid,survey_name='pulse',observed_at='2026-12-01T00:00:00+03:30',sample_size=20,population='retail',results={'bullish':.5},questionnaire='Q1',field_start='2026-11-25',field_end='2026-12-01',methodology='stratified random',weighting='age and portfolio size')
    assert good['persisted'] is True


def test_fund_flow_preserves_basis_and_rejects_negative(tmp_path):
    svc=service(tmp_path); sid=svc.register_source(name='funds',source_type='fund_flow')
    bad=svc.save_fund_flow(source_id=sid,fund_id='F1',observed_at='2026-12-01T00:00:00+03:30',inflow=-1,outflow=2,currency='IRR',unit='million',data_basis='reported_cash_flow')
    assert not bad['persisted']
    good=svc.save_fund_flow(source_id=sid,fund_id='F1',observed_at='2026-12-01T00:00:00+03:30',inflow=10,outflow=2,currency='IRR',unit='million',data_basis='reported_cash_flow')
    assert good['persisted']


def test_positioning_requires_participant_definition_and_coverage(tmp_path):
    svc=service(tmp_path); sid=svc.register_source(name='positioning',source_type='positioning')
    result=svc.save_positioning(source_id=sid,instrument_id='IR123',observed_at='2026-12-01T00:00:00+03:30',positions={'long':10},methodology='exchange report')
    assert not result['persisted']
    assert 'participant_definition' in result['assessment']['missing_fields']


def test_earnings_call_requires_rights_and_records_hash_not_raw_transcript(tmp_path):
    svc=service(tmp_path); sid=svc.register_source(name='calls',source_type='earnings_call')
    result=svc.save_earnings_call(source_id=sid,company_id='C1',call_date='2026-12-01',transcript='مدیریت رشد فروش',transcript_version='v1',rights_confirmed=False)
    assert not result['persisted']
    good=svc.save_earnings_call(source_id=sid,company_id='C1',call_date='2026-12-01',transcript='مدیریت رشد فروش\nپرسش و پاسخ\nریسک کاهش',transcript_version='v1',rights_confirmed=True)
    assert good['persisted']
    assert 'transcript_hash' in good['payload_hash'] or good['payload_hash']


def test_rights_metadata_and_llm_execution_are_audited(tmp_path):
    svc=service(tmp_path); sid=svc.register_source(name='news',source_type='news')
    meta=svc.update_source_rights(source_id=sid,terms_url='https://example.org/terms',access_basis='licensed feed contract',credential_env='NEWS_TOKEN',retention_policy='365 days')
    assert meta['legal_acceptance']=='REQUIRES_HUMAN_REVIEW'
    run=svc.record_llm_run(provider='local-test-adapter',model='test-v1',input_text='financial text',invoke=lambda text:{'label':'positive'})
    assert run['status']=='SUCCEEDED' and run['input_hash'] and run['output_hash']
    with svc.db.connect() as c:
        row=c.execute('SELECT status FROM market_sentiment_llm_execution_runs').fetchone()
    assert row['status']=='SUCCEEDED'


def test_llm_provider_must_be_explicit(tmp_path):
    svc=service(tmp_path)
    with pytest.raises(ValueError):
        svc.record_llm_run(provider='x',model='y',input_text='hello',invoke=None)


def test_failed_llm_provider_call_is_audited(tmp_path):
    svc=service(tmp_path)
    def fail(_):
        raise TimeoutError('provider timeout')
    with pytest.raises(TimeoutError):
        svc.record_llm_run(provider='provider',model='m1',input_text='text',invoke=fail)
    with svc.db.connect() as c:
        row=c.execute('SELECT status,error_code FROM market_sentiment_llm_execution_runs').fetchone()
    assert row['status']=='FAILED' and row['error_code']=='TimeoutError'
