from pathlib import Path
import pytest
from unittest.mock import patch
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


def test_event_repository_normalizes_timestamps_and_reads_read_only(tmp_path):
 root=Path(__file__).resolve().parents[1]
 db=Database(tmp_path/'readonly-events.sqlite3'); db.initialize(root/'database/schema')
 repo=EventRepository(db)
 repo.save_event({'event_id':'utc-event','timestamp':'2026-01-01T10:00:00+03:30',
                  'title':'test event','source':'CODAL'})
 with patch.object(Database, 'execute', side_effect=AssertionError('write-capable read path used')):
  event=repo.get_event('utc-event')
  calendar=repo.calendar()
 assert event is not None
 assert event['event_timestamp'].endswith('+00:00')
 assert len(calendar)==1


def test_event_repository_rejects_timezone_naive_timestamps(tmp_path):
 root=Path(__file__).resolve().parents[1]
 db=Database(tmp_path/'naive-events.sqlite3'); db.initialize(root/'database/schema')
 repo=EventRepository(db)
 with pytest.raises(ValueError, match='timezone'):
  repo.save_event({'event_id':'naive','timestamp':'2026-01-01','title':'bad','source':'CODAL'})
