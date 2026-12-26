"""Evidence-gated canonical concept mapping for Codal financial line items.

No fuzzy matching and no default concept aliases are shipped. Only mappings
explicitly reviewed and marked verified can be applied to extracted rows.
"""
from __future__ import annotations

import re
from contextlib import closing
from datetime import datetime, timezone

from src.core.database import Database


def _now():
    return datetime.now(timezone.utc).isoformat()


def normalize_label(value):
    if value is None:
        return ""
    text = str(value).strip()
    text = text.replace("ي", "ی").replace("ك", "ک")
    text = text.replace("ۀ", "ه").replace("ة", "ه")
    text = text.replace("\u200c", " ").replace("\u200f", "").replace("\u200e", "")
    text = re.sub(r"[\u064b-\u065f\u0670]", "", text)
    text = re.sub(r"[\s\u00a0]+", " ", text)
    text = re.sub(r"[،؛,:：;]+", " ", text)
    return re.sub(r"\s+", " ", text).strip().casefold()


def _database(db):
    return db if isinstance(db, Database) else Database(db)


def _connect(db_path, *, readonly=False):
    database = _database(db_path)
    return database.connect_readonly() if readonly else database.connect()


def register_concept(db_path, concept_id, *, canonical_name, statement_type,
                     definition, reference):
    values = [concept_id, canonical_name, statement_type, definition, reference]
    if any(not isinstance(x, str) or not x.strip() for x in values):
        raise ValueError("Concept ID, name, statement type, definition and reference are required")
    with closing(_connect(db_path)) as con, con:
        con.execute("""INSERT INTO canonical_financial_concepts
            (concept_id, canonical_name, statement_type, definition, reference, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(concept_id) DO UPDATE SET canonical_name=excluded.canonical_name,
            statement_type=excluded.statement_type, definition=excluded.definition,
            reference=excluded.reference, updated_at=excluded.updated_at""",
            (concept_id.strip(), canonical_name.strip(), statement_type.strip(),
             definition.strip(), reference.strip(), _now(), _now()))
    return concept_id.strip()


def register_label_mapping(db_path, source_label, concept_id, *, evidence_reference,
                           reviewed_by, status="candidate", source_name="codal"):
    normalized = normalize_label(source_label)
    if not normalized:
        raise ValueError("Source label is empty")
    if not isinstance(evidence_reference, str) or not evidence_reference.strip():
        raise ValueError("Evidence reference is required")
    if not isinstance(reviewed_by, str) or not reviewed_by.strip():
        raise ValueError("Reviewer identity is required")
    if status not in ("candidate", "verified", "rejected"):
        raise ValueError("Invalid mapping status")
    with closing(_connect(db_path)) as con, con:
        if not con.execute("SELECT 1 FROM canonical_financial_concepts WHERE concept_id=?", (concept_id,)).fetchone():
            raise ValueError("Canonical concept is not registered")
        existing = con.execute("SELECT concept_id FROM codal_financial_concept_map WHERE source_label_normalized=?", (normalized,)).fetchone()
        if existing and existing["concept_id"] != concept_id:
            raise ValueError("Source label already maps to a different concept; resolve conflict explicitly")
        con.execute("""INSERT INTO codal_financial_concept_map
            (source_label_raw, source_label_normalized, concept_id, source_name,
             mapping_status, evidence_reference, reviewed_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_label_normalized) DO UPDATE SET
             source_label_raw=excluded.source_label_raw, concept_id=excluded.concept_id,
             source_name=excluded.source_name, mapping_status=excluded.mapping_status,
             evidence_reference=excluded.evidence_reference, reviewed_by=excluded.reviewed_by,
             updated_at=excluded.updated_at""",
            (str(source_label), normalized, concept_id, source_name, status,
             evidence_reference.strip(), reviewed_by.strip(), _now(), _now()))
    return {"source_label_normalized": normalized, "concept_id": concept_id, "mapping_status": status}


def resolve_label(db_path, source_label):
    normalized = normalize_label(source_label)
    if not normalized:
        return {"canonical_concept_id": None, "mapping_status": "unmapped", "mapping_id": None}
    with closing(_connect(db_path, readonly=True)) as con:
        row = con.execute("""SELECT map_id, concept_id, mapping_status
            FROM codal_financial_concept_map WHERE source_label_normalized=?""", (normalized,)).fetchone()
    if not row or row["mapping_status"] != "verified":
        return {"canonical_concept_id": None,
                "mapping_status": row["mapping_status"] if row else "unmapped",
                "mapping_id": row["map_id"] if row else None}
    return {"canonical_concept_id": row["concept_id"],
            "mapping_status": "verified", "mapping_id": row["map_id"]}


def apply_existing_mappings(db_path):
    """Apply only verified exact-label mappings to already extracted rows."""
    with closing(_connect(db_path)) as con, con:
        result = con.execute("""UPDATE codal_extracted_statement_rows
            SET canonical_concept_id=(SELECT m.concept_id FROM codal_financial_concept_map m
                WHERE m.source_label_normalized=codal_extracted_statement_rows.source_label_normalized
                  AND m.mapping_status='verified'),
                canonical_mapping_id=(SELECT m.map_id FROM codal_financial_concept_map m
                WHERE m.source_label_normalized=codal_extracted_statement_rows.source_label_normalized
                  AND m.mapping_status='verified'),
                canonical_mapping_status=CASE WHEN EXISTS (
                    SELECT 1 FROM codal_financial_concept_map m
                    WHERE m.source_label_normalized=codal_extracted_statement_rows.source_label_normalized
                      AND m.mapping_status='verified') THEN 'verified' ELSE 'unmapped' END""")
        return result.rowcount
