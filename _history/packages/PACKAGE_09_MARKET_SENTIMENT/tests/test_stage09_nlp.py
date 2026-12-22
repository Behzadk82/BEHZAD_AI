import json, sqlite3
from unittest.mock import patch
import pytest
from src.market_sentiment.nlp import FinancialNLPConfig, FinancialNLPError, FinancialNLPProvider
from src.market_sentiment.service import MarketSentimentService
from src.core.database import Database

class FakeResponse:
 def __init__(self, body): self.body=body
 def __enter__(self): return self
 def __exit__(self,*args): return False
 def read(self, n=-1): return self.body[:n]

def provider():
 return FinancialNLPProvider(FinancialNLPConfig('https://provider.example/v1','test-token','test-model'))

def test_provider_refuses_without_explicit_data_processing_approval():
 with pytest.raises(FinancialNLPError, match='DATA_PROCESSING_APPROVAL_REQUIRED'):
  provider().analyze('financial text')

def test_provider_requires_https_and_complete_configuration():
 with pytest.raises(FinancialNLPError, match='HTTPS_PROVIDER_URL_REQUIRED'):
  FinancialNLPProvider(FinancialNLPConfig('http://provider.example/v1','x','m')).analyze('x',data_processing_approved=True)

def test_provider_validates_and_returns_provenance():
 result={'summary':'Revenue increased','sentiment':'positive','confidence':0.8,'drivers':['revenue'],'risks':[],'entities':[]}
 body=json.dumps({'choices':[{'message':{'content':json.dumps(result)}}],'usage':{'total_tokens':20}}).encode()
 with patch('urllib.request.urlopen',return_value=FakeResponse(body)):
  out=provider().analyze('Revenue increased',data_processing_approved=True)
 assert out['sentiment']=='positive' and out['confidence']==0.8
 assert len(out['request_hash'])==64 and len(out['response_hash'])==64

def test_service_persists_provider_run_without_raw_prompt(tmp_path):
 db=Database(tmp_path/'central.sqlite3'); db.initialize(__import__('pathlib').Path(__file__).resolve().parents[1]/'database'/'schema')
 result={'provider':'test','model':'m','prompt_version':'v1','request_hash':'a'*64,'response_hash':'b'*64,'sentiment':'neutral','confidence':0.5,'analysis':{'summary':'ok','sentiment':'neutral','confidence':0.5,'drivers':[],'risks':[],'entities':[]},'created_at':'2026-12-14T00:00:00+00:00','data_processing_approved':True}
 class Stub:
  def analyze(self,text,*,data_processing_approved=False):
   assert data_processing_approved is True
   return result
 svc=MarketSentimentService(db=db)
 out=svc.analyze_financial_text_with_provider('private raw prompt',data_processing_approved=True,provider=Stub())
 row=db.execute('SELECT * FROM market_sentiment_llm_runs')[0]
 assert out['request_hash']==row['request_hash'] and row['data_processing_approved']==1
 assert 'private raw prompt' not in row['result_json']
