import pytest
from pathlib import Path
from src.market_sentiment.engine import *
from src.market_sentiment.connectors import parse_rss_atom
from src.market_sentiment.service import MarketSentimentService
from src.core.database import Database
def test_sentiment():
 assert analyze_text("رشد سود و بهبود فروش")['sentiment_label']=='positive'; assert analyze_text("کاهش درآمد و زیان")['sentiment_label']=='negative'; assert analyze_text("گزارش منتشر شد")['confidence']==0
def test_ner():
 e=financial_entities("نماد فملی EPS و افزایش سرمایه"); assert any(x['entity_type']=='TICKER' for x in e) and any(x['entity_type']=='EVENT' for x in e)
def test_dedup():
 r=deduplicate_items([{'title':'خبر رشد سود','body':'متن'}, {'title':'خبر رشد سود','body':'متن'}]); assert len(r['items'])==1 and len(r['duplicates'])==1
def test_credibility():
 assert source_credibility(primary_source=True)['score']>source_credibility()['score']
 with pytest.raises(ValueError): source_credibility(transparency=2)
def test_rss():
 x=parse_rss_atom('<rss><channel><item><title>خبر</title><description>رشد</description><link>https://x.test</link></item></channel></rss>'.encode('utf-8'),'s'); assert x[0]['title']=='خبر'
def test_transcript_and_calibration():
 assert 'sentiment_label' in analyze_transcript('مدیریت رشد\nپرسش و پاسخ\nریسک کاهش')['qa']; assert calibration_metrics([.9,.8,.2,.1],[1,1,0,0])['brier_score']<.05
def test_db_ingestion(tmp_path):
 db=Database(tmp_path/'db.sqlite3'); svc=MarketSentimentService(db); svc.settings=type('S',(),{'project_root':Path(__file__).resolve().parents[1]})(); svc.initialize(); sid=svc.register_source(name='test',source_type='news'); r=svc.ingest_items([{'source_id':sid,'source_type':'news','title':'رشد سود','body':'بهبود'}]); assert len(r['inserted'])==1 and len(svc.history(sid))==1
def test_observation_type_enforced(tmp_path):
 svc=MarketSentimentService(Database(tmp_path/'db.sqlite3')); svc.settings=type('S',(),{'project_root':Path(__file__).resolve().parents[1]})(); svc.initialize(); sid=svc.register_source(name='survey',source_type='survey'); svc.save_survey(source_id=sid,survey_name='pulse',observed_at='2026-01-01T00:00:00+03:30',sample_size=20,population='retail',results={'bullish':.5})
 with pytest.raises(ValueError): svc.save_fund_flow(source_id=sid,fund_id='f',observed_at='2026-01-01T00:00:00+03:30',inflow=10,outflow=2,currency='IRR',unit='million')


def test_source_register_covers_stage09_external_sources():
    from src.market_sentiment.source_governance import source_readiness_report
    rows = source_readiness_report()
    keys = {x["source_key"] for x in rows}
    assert {"tsetmc_rest", "codal_disclosures", "fipiran_fund_metrics", "x_api", "reddit_data_api", "telegram_content", "investor_surveys", "trader_positioning", "earnings_call_transcripts"} <= keys


def test_telegram_social_collection_fails_closed_without_scoped_consent():
    from src.market_sentiment.source_governance import assess_social_use
    result = assess_social_use("telegram", rights_confirmed=True)
    assert result["allowed"] is False
    assert result["status"] == "BLOCKED"


def test_telegram_exception_requires_each_consent_condition():
    from src.market_sentiment.source_governance import assess_social_use
    result = assess_social_use("telegram", rights_confirmed=True, individual_consent=True, consent_scope_matches=True)
    assert result["allowed"] is True


def test_reddit_requires_rightsholder_permission_for_analysis_use():
    from src.market_sentiment.source_governance import assess_social_use
    assert not assess_social_use("reddit")["allowed"]
    assert assess_social_use("reddit", rights_confirmed=True)["allowed"]


def test_unknown_social_platform_fails_closed():
    from src.market_sentiment.source_governance import assess_social_use
    assert not assess_social_use("unknown_platform")["allowed"]


def _runtime_service(tmp_path):
    svc=MarketSentimentService(Database(tmp_path/'runtime.sqlite3'))
    svc.settings=type('S',(),{'project_root':Path(__file__).resolve().parents[1]})()
    svc.initialize()
    return svc


def test_source_runtime_blocks_unverified_terms_and_records_check(tmp_path):
    from src.market_sentiment.source_runtime import SourceRuntime
    svc=_runtime_service(tmp_path)
    sid=svc.register_source(name='licensed-news',source_type='news',url='https://example.test/feed')
    result=SourceRuntime(svc).check(sid)
    assert result['status']=='BLOCKED'
    assert result['error_code']=='RIGHTS_METADATA_NOT_RECORDED'
    assert SourceRuntime(svc).history(sid)[0]['status']=='BLOCKED'


def test_source_runtime_ingests_verified_rss_and_tracks_hash(tmp_path,monkeypatch):
    from src.market_sentiment import source_runtime
    from src.market_sentiment.source_runtime import SourceRuntime
    svc=_runtime_service(tmp_path)
    sid=svc.register_source(name='licensed-news',source_type='news',url='https://example.test/feed')
    payload='<rss><channel><item><title>رشد سود</title><description>بهبود فروش</description><link>https://example.test/a</link><guid>1</guid></item></channel></rss>'.encode('utf-8')
    monkeypatch.setattr(source_runtime,'_fetch',lambda *a,**k:(payload,200,'application/rss+xml',12))
    svc.update_source_rights(source_id=sid,terms_url='https://example.test/terms',
        access_basis='Public RSS feed with explicit permitted reuse reviewed by operator.',
        retention_policy='Store raw source text for 30 days; retain hashes and derived metrics.')
    result=SourceRuntime(svc).check(sid,terms_verified=True)
    assert result['status']=='OK' and result['records_seen']==1 and result['records_inserted']==1
    assert result['response_hash'] and result['http_status']==200
    assert len(svc.history(sid))==1


def test_source_runtime_social_fails_closed(tmp_path):
    from src.market_sentiment.source_runtime import SourceRuntime
    svc=_runtime_service(tmp_path)
    sid=svc.register_source(name='social',source_type='social',url='https://example.test/api')
    result=SourceRuntime(svc).check(sid,platform='telegram',rights_confirmed=True)
    assert result['status']=='BLOCKED'
    assert result['error_code']=='RIGHTS_METADATA_NOT_RECORDED'


def test_source_runtime_json_parser_rejects_bad_shape():
    from src.market_sentiment.source_runtime import _json_records, SourceRuntimeError
    with pytest.raises(SourceRuntimeError):
        _json_records(b'{"unexpected":{}}','s','news')


def test_source_runtime_summary_and_history_limits(tmp_path):
    from src.market_sentiment.source_runtime import SourceRuntime
    svc=_runtime_service(tmp_path)
    sid=svc.register_source(name='news',source_type='news')
    runtime=SourceRuntime(svc)
    runtime.check(sid)
    assert runtime.summary()[0]['last_status']=='BLOCKED'
    with pytest.raises(ValueError): runtime.history(sid,501)


def test_source_rights_metadata_requires_terms_basis_and_retention(tmp_path):
    svc=_runtime_service(tmp_path)
    sid=svc.register_source(name='licensed-news',source_type='news',url='https://example.test/feed')
    with pytest.raises(ValueError):
        svc.update_source_rights(source_id=sid,terms_url='http://example.test/terms',
            access_basis='short',retention_policy='none')
    result=svc.update_source_rights(source_id=sid,terms_url='https://example.test/terms',
        access_basis='Public feed access and reuse terms reviewed by operator.',
        retention_policy='Retain source payload for 30 days; retain derived features.')
    assert result['rights_metadata_recorded'] is True

@pytest.mark.parametrize('kind,payload', [
    ('survey', {'survey_name':'weekly pulse','observed_at':'2026-12-10T00:00:00+03:30','sample_size':250,
        'population':'retail investors','results':{'bullish':0.42},'questionnaire':'Q1 wording',
        'field_start':'2026-12-08','field_end':'2026-12-10','methodology':'stratified random sample','weighting':'portfolio size'}),
    ('fund_flow', {'fund_id':'F-01','observed_at':'2026-12-10T00:00:00+03:30','inflow':100.0,'outflow':80.0,
        'currency':'IRR','unit':'million','data_basis':'unit_change'}),
    ('positioning', {'instrument_id':'INS-01','observed_at':'2026-12-10T00:00:00+03:30','positions':{'long':120,'short':80},
        'methodology':'published exchange positioning report','participant_definition':'reporting members','coverage':0.85}),
    ('earnings_call', {'company_id':'CO-01','call_date':'2026-12-10','transcript':'Prepared remarks: رشد فروش\nپرسش و پاسخ\nکاهش هزینه',
        'transcript_version':'licensed-v1','rights_confirmed':True}),
])
def test_runtime_ingests_typed_json_observations(tmp_path,monkeypatch,kind,payload):
    from src.market_sentiment import source_runtime
    from src.market_sentiment.source_runtime import SourceRuntime
    svc=_runtime_service(tmp_path)
    sid=svc.register_source(name=kind,source_type=kind,url='https://example.test/data')
    svc.update_source_rights(source_id=sid,terms_url='https://example.test/terms',
        access_basis='Authorized JSON API access and reuse terms reviewed by operator.',
        retention_policy='Retain source payload for 30 days and derived metrics thereafter.')
    body=__import__('json').dumps([payload],ensure_ascii=False).encode('utf-8')
    monkeypatch.setattr(source_runtime,'_fetch',lambda *a,**k:(body,200,'application/json',9))
    result=SourceRuntime(svc).check(sid,terms_verified=True)
    assert result['status']=='OK' and result['records_seen']==1 and result['records_inserted']==1
    rows=svc.db.execute('SELECT payload_json FROM market_sentiment_observations WHERE source_id=?',(sid,))
    assert len(rows)==1
    if kind=='earnings_call':
        assert 'transcript_hash' in rows[0]['payload_json'] and 'licensed-v1' in rows[0]['payload_json']


def test_social_runtime_requires_source_specific_credential(tmp_path,monkeypatch):
    from src.market_sentiment.source_runtime import SourceRuntime
    svc=_runtime_service(tmp_path)
    sid=svc.register_source(name='x-api',source_type='social',url='https://example.test/api')
    svc.update_source_rights(source_id=sid,terms_url='https://example.test/terms',
        access_basis='Official API tier and content processing rights reviewed by operator.',
        retention_policy='Retain permitted post metadata only.',credential_env='STAGE09_X_TOKEN')
    result=SourceRuntime(svc).check(sid,terms_verified=True,platform='x',rights_confirmed=True)
    assert result['status']=='BLOCKED' and result['error_code']=='SOCIAL_CREDENTIAL_MISSING'
    monkeypatch.setenv('STAGE09_X_TOKEN','test-token')


def test_iran_news_feed_candidates_are_not_marked_accepted_without_review():
    from src.market_sentiment.source_governance import source_readiness_report
    rows=source_readiness_report()
    candidates={x['source_key']:x for x in rows}
    for key in ('boursenews_rss','nabzebourse_rss','boursepress_rss','poolnews_bourse_rss'):
        assert candidates[key]['status']=='CANDIDATE_UNVERIFIED_TERMS'
        assert candidates[key]['access_mode']=='publisher_rss'
