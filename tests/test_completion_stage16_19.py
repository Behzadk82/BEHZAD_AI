from src.analyst_knowledge.engine import knowledge_catalog, assess_competency_evidence

def test_knowledge_catalog_has_twenty_independent_items():
    assert knowledge_catalog()['competency_count'] == 20

def test_competency_requires_traceable_evidence():
    item = 'شناخت ساختار بازارهای مالی'
    result = assess_competency_evidence({item:{'score':.8,'evidence':'exam','source':'assessment-1','assessed_at':'2026-12-11'}})
    assert result['competency_count'] == 20
    assert result['assessed_count'] == 1
    assert result['items']['18.1'][item]['status'] == 'EVIDENCE_ASSESSED'
