from src.behavioral_finance.master_catalog import assess, validate_evidence, UNRESOLVED
import pytest
def test_prospect_master_reference_not_assumed():
 x=assess({}); assert x['items']['16.10']['status']=='AWAITING_MASTER_REFERENCE'; assert x['items']['16.10']['confirmed_name'] is None
def test_evidence_requires_source_and_timestamp():
 with pytest.raises(ValueError): validate_evidence({'evidence':'survey'})
def test_scores_bounded():
 with pytest.raises(ValueError): validate_evidence({'evidence':'x','source':'s','observed_at':'2026-01-01T00:00:00Z','score':1.2})
def test_evidence_is_not_diagnosis():
 x=assess({'16.1':{'evidence':'survey result','source':'survey-1','observed_at':'2026-01-01T00:00:00Z','score':.7}}); assert x['items']['16.1']['status']=='EVIDENCE_RECORDED_NOT_DIAGNOSIS'
