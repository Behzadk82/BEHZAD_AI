from pathlib import Path
import pytest
from src.core.database import Database
from src.market_intelligence.event_repository import EventRepository
from src.market_intelligence.events import event_study,expectation_surprise

def test_event_storage_and_price_link(tmp_path):
 root=Path(__file__).resolve().parents[1]; db=Database(tmp_path/'db.sqlite3'); db.initialize(root/'database/schema'); repo=EventRepository(db)
 e={'event_id':'e1','subject_key':'IR-TEST','event_type':'material_disclosure','timestamp':'2026-01-01T10:00:00+03:30','title':'افشای اطلاعات بااهمیت','source':'CODAL','source_quality':'official','expected_value':10,'actual_value':12}
 assert repo.save_event(e)['classification']==['material_disclosure']; assert repo.get_event('e1')
 assert repo.save_reaction('e1','IR-TEST','market_observation:1',100,105,'2026-01-01T10:05:00+03:30')['return']==pytest.approx(.05)
 assert len(repo.calendar('IR-TEST'))==1

def test_surprise_and_study():
 assert expectation_surprise(100,110)['surprise']==10
 assert event_study([.02,.01,-.01],[.01,0,0],[1],1,1)[0]['car']==pytest.approx(.01)

def test_requires_source(tmp_path):
 root=Path(__file__).resolve().parents[1]; db=Database(tmp_path/'db.sqlite3'); db.initialize(root/'database/schema')
 with pytest.raises(ValueError): EventRepository(db).save_event({'event_id':'x','timestamp':'2026-01-01','title':'x'})
