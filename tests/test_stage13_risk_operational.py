from pathlib import Path
import pytest
from unittest.mock import patch
from src.core.database import Database
from src.risk.operational import *
def test_risk_calculations_and_limits():
 assert credit_risk(1000,.02,.5)['expected_loss']==10
 assert liquidity_risk(200,100)['liquidation_days_at_full_adv']==2
 assert operational_risk([1,2])['total_loss']==3
 assert counterparty_exposure({'A':20,'B':30})['largest_share']==.6
 assert risk_limits({'var':.04},{'var':.05})['var']['status']=='OK'
 assert risk_monitor({'var':.06},{'var':.05})['status']=='BREACH'
def test_persist_risk_assessment(tmp_path):
 root=Path(__file__).resolve().parents[1];db=Database(tmp_path/'db.sqlite3');db.initialize(root/'database/schema')
 report=integrated_risk_report([-.02,.01,.005,-.01],[100,98,99,98],[40,60])
 repo=RiskRepository(db);saved=repo.save_assessment('portfolio-1','market','2026-01-01',{'n':4},report,['market_observations:1'])
 assert saved['status']=='RECORDED' and len(repo.history('portfolio-1'))==1
def test_boolean_numeric_inputs_are_rejected():
 with pytest.raises(ValueError): credit_risk(True, .02, .5)
 with pytest.raises(ValueError): counterparty_exposure({"A": True})
 with pytest.raises(ValueError): risk_limits({"var": True}, {"var": .1})

def test_risk_history_uses_read_only_gateway(tmp_path):
 root=Path(__file__).resolve().parents[1]
 db=Database(tmp_path/'readonly.sqlite3'); db.initialize(root/'database/schema')
 repository=RiskRepository(db)
 repository.save_assessment('portfolio-2','market','2026-01-01',{'n':2},{'var':.1},['source:1'])
 with patch.object(Database, 'execute', side_effect=AssertionError('read/write query path used')):
  history=repository.history('portfolio-2')
 assert len(history)==1

def test_invalid_inputs():
 with pytest.raises(ValueError):credit_risk(100,1.2,.5)
 with pytest.raises(ValueError):liquidity_risk(100,0)
 with pytest.raises(ValueError):risk_limits({'x':1},{'x':-1})
