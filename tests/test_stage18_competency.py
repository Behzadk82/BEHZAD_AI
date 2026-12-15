import pytest
from src.analyst_knowledge.evidence import competency_items,validate_assessment

def item(kind='KNOWLEDGE'): return {'score':.8,'evidence':'documented assessment','source':'assessment-001','assessed_at':'2026-12-01T10:00:00Z','assessor':'reviewer-1','assessment_type':kind,'confidence':.9}
def test_twenty_items_exist(): assert len(competency_items())==20
def test_knowledge_not_verified_competency(): assert validate_assessment(item('KNOWLEDGE'))
def test_verified_requires_evidence_fields():
 x=item('VERIFIED_COMPETENCY'); x.pop('source')
 with pytest.raises(ValueError): validate_assessment(x)
def test_type_is_explicit():
 x=item(); x['assessment_type']='AUTO_CONFIRMED'
 with pytest.raises(ValueError): validate_assessment(x)
