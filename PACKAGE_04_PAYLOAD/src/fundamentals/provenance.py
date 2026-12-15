"""Lineage envelopes for fundamental metrics and derived results."""
from __future__ import annotations
import hashlib, json

class ProvenanceError(ValueError): pass

def metric_provenance(*, metric_id, value, formula, inputs, source_document_ids=None, source_row_ids=None, formula_version="1.0"):
    if not metric_id or not formula: raise ProvenanceError("metric_id and formula are required")
    if not isinstance(inputs,dict) or not inputs: raise ProvenanceError("inputs must be a non-empty mapping")
    docs=sorted(set(source_document_ids or [])); rows=sorted(set(source_row_ids or []))
    status="traceable" if docs and rows else "unverified_source_lineage"
    payload={"metric_id":metric_id,"value":value,"formula":formula,"formula_version":formula_version,
             "inputs":inputs,"source_document_ids":docs,"source_row_ids":rows,"lineage_status":status}
    raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
    payload["lineage_hash"]=hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return payload
