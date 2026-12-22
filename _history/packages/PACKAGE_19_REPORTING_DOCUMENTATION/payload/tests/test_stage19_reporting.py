import pytest
from src.reporting.provenance import validate_provenance,canonical_hash

def src(): return [{'source_id':'codal','retrieved_at':'2026-12-01T10:00:00Z','data_timestamp':'2026-11-30T00:00:00Z','query_or_record_ref':'letter-123'}]
def test_provenance_requires_traceability(): assert validate_provenance(src())['valid']
def test_missing_source_timestamp_rejected(): assert not validate_provenance([{'source_id':'x'}])['valid']
def test_hash_is_deterministic(): assert canonical_hash({'b':2,'a':1})==canonical_hash({'a':1,'b':2})
def test_non_json_nan_rejected():
 with pytest.raises(ValueError): canonical_hash({'x':float('nan')})
