"""BEHZAD_AI - structured Codal financial statement extraction."""

from __future__ import annotations

import hashlib
import html
import json
import re
from src.core.database import Database
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


PERSIAN_DIGITS = str.maketrans(
    "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
    "01234567890123456789"
)

STATEMENT_TERMS = {
    "balance_sheet": (
        "ترازنامه", "صورت وضعیت مالی", "وضعیت مالی",
        "دارایی", "بدهی", "حقوق مالکانه"
    ),
    "income_statement": (
        "سود و زیان", "صورت سود", "درآمد عملیاتی",
        "هزینه های عملیاتی", "سود خالص", "زیان خالص"
    ),
    "cash_flow": (
        "جریان وجوه نقد", "جریان های نقدی",
        "فعالیت های عملیاتی", "فعالیت‌های عملیاتی",
        "وجه نقد", "صورت جریان نقد"
    ),
    "equity_changes": (
        "تغییرات حقوق مالکانه", "تغییرات حقوق صاحبان سهام",
        "سود انباشته"
    ),
}

UNIT_TERMS = (
    "ریال", "میلیون ریال", "میلیارد ریال",
    "تومان", "میلیون تومان", "میلیارد تومان",
    "درصد", "سهم", "عدد"
)


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    text = html.unescape(str(value))
    text = text.translate(PERSIAN_DIGITS)
    text = text.replace("\u200c", " ").replace("\xa0", " ")
    text = re.sub(r"[ \t\r\n]+", " ", text)
    return text.strip()


def parse_numeric(value: Any):
    """Parse a displayed number without applying unit conversion or adjustment."""
    text = normalize_text(value)
    if not text:
        return None

    # A displayed reporting date is not a financial amount. Keep its raw
    # representation in the extracted row, but never coerce 1404/09/30
    # into the misleading numeric value 14040930.
    if re.fullmatch(r"(?:13|14|15)\d{2}[/-](?:0?[1-9]|1[0-2])[/-](?:0?[1-9]|[12]\d|3[01])", text):
        return None
    if re.fullmatch(r"20\d{2}[/-](?:0?[1-9]|1[0-2])[/-](?:0?[1-9]|[12]\d|3[01])", text):
        return None

    text = text.replace("٬", "").replace(",", "").replace("،", "")
    text = text.replace("−", "-").replace("٫", ".")
    text = text.replace(" ", "")

    if text in {"-", "—", "–", "نا مشخص", "نامشخص", "ندارد"}:
        return None

    negative_parentheses = text.startswith("(") and text.endswith(")")
    if negative_parentheses:
        text = text[1:-1]

    cleaned = re.sub(r"[^0-9.\-+]", "", text)
    if not cleaned or cleaned in {"+", "-", ".", "-.", "+."}:
        return None

    try:
        number = float(cleaned)
    except ValueError:
        return None

    if negative_parentheses:
        number = -abs(number)

    if number != number or number in (float("inf"), float("-inf")):
        return None

    return number


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self._table = None
        self._row = None
        self._cell = None
        self._cell_tag = None
        self._title = []
        self._capture_title = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "table":
            if self._table is None:
                self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
            self._cell_tag = tag
        elif tag in ("caption", "title"):
            self._capture_title = True

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)
        if self._capture_title:
            self._title.append(data)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ("td", "th") and self._cell is not None:
            # Preserve source-rendered digits and original displayed values.
            raw_cell = html.unescape(" ".join(self._cell))
            raw_cell = raw_cell.replace("\u200c", " ").replace("\xa0", " ")
            raw_cell = re.sub(r"[ \t\r\n]+", " ", raw_cell).strip()
            self._row.append(raw_cell)
            self._cell = None
            self._cell_tag = None
        elif tag == "tr" and self._row is not None:
            if any(cell for cell in self._row):
                self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            if self._table:
                self.tables.append(self._table)
            self._table = None
        elif tag in ("caption", "title"):
            self._capture_title = False


def extract_html_tables(source_html: str):
    parser = _TableParser()
    parser.feed(source_html or "")
    parser.close()
    return parser.tables


class _VisibleTextParser(HTMLParser):
    """Collect visible document text outside table extraction."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"script", "style", "noscript"}:
            self._hidden_depth += 1

    def handle_endtag(self, tag):
        if tag.lower() in {"script", "style", "noscript"} and self._hidden_depth:
            self._hidden_depth -= 1

    def handle_data(self, data):
        if not self._hidden_depth and data and data.strip():
            self.parts.append(data)


def extract_visible_text(source_html: str) -> str:
    parser = _VisibleTextParser()
    parser.feed(source_html or "")
    parser.close()
    return normalize_text(" ".join(parser.parts))


def classify_statement(table, surrounding_text=""):
    sample = normalize_text(surrounding_text + " " + " ".join(
        " ".join(row) for row in table[:12]
    )).lower()

    scores = {
        kind: sum(1 for term in terms if term.lower() in sample)
        for kind, terms in STATEMENT_TERMS.items()
    }

    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return "unclassified"
    if list(scores.values()).count(scores[best]) > 1:
        return "ambiguous"
    return best


def _find_unit(text):
    """Return a statement unit only when the source explicitly declares it.

    A row label such as «تعداد سهام» or «درصد مالکیت» is not a
    statement-wide unit declaration and must not be used to infer one.
    """
    normalized = normalize_text(text)
    units = sorted(UNIT_TERMS, key=len, reverse=True)
    unit_pattern = "|".join(re.escape(unit) for unit in units)
    declaration = re.compile(
        rf"(?:مبالغ|ارقام|واحد|تمام\s*ارقام|ارقام\s*مالی)"
        rf"\s*(?:به|:|=)\s*({unit_pattern})(?![\w])"
    )
    match = declaration.search(normalized)
    return match.group(1) if match else None


def _find_dates(text):
    normalized = normalize_text(text)
    patterns = (
        r"(?<!\d)(13\d{2}|14\d{2}|15\d{2})[/-](0?[1-9]|1[0-2])[/-](0?[1-9]|[12]\d|3[01])(?!\d)",
        r"(?<!\d)(20\d{2})[/-](0?[1-9]|1[0-2])[/-](0?[1-9]|[12]\d|3[01])(?!\d)",
    )
    found = []
    for pattern in patterns:
        found.extend(match.group(0) for match in re.finditer(pattern, normalized))
    # Preserve the complete source-rendered date as a scalar SQLite TEXT value.
    return list(dict.fromkeys(found))




def _row_records(table):
    records = []
    if not table:
        return records

    def raw_display(value):
        if value is None:
            return ""
        value = html.unescape(str(value))
        value = value.replace("\u200c", " ").replace("\xa0", " ")
        value = re.sub(r"[ \t\r\n]+", " ", value)
        return value.strip()

    def is_header_row(row):
        if not row:
            return False
        first = normalize_text(row[0]).strip().lower()
        header_terms = {
            "شرح", "شرح قلم", "عنوان", "ردیف",
            "موضوع", "سرفصل", "شرح حساب"
        }
        return first in header_terms

    has_header = is_header_row(table[0])
    first_data_index = 1 if has_header else 0
    header_cells = [raw_display(cell) for cell in table[0]] if has_header else []

    for index, row in enumerate(table[first_data_index:], start=first_data_index):
        raw_cells = [raw_display(cell) for cell in row]
        if not any(raw_cells):
            continue

        label = normalize_text(raw_cells[0]) if raw_cells else ""
        values = []

        for col_index, raw_value in enumerate(raw_cells[1:], start=1):
            values.append({
                "column_index": col_index,
                "column_header": (
                    header_cells[col_index]
                    if col_index < len(header_cells) else None
                ),
                "display_value": raw_value,
                "numeric_value": parse_numeric(raw_value),
            })

        records.append({
            "row_index": index,
            "item_label": label or None,
            "item_code": None,
            "values": values,
        })

    return records


def extract_document(
    source_html: str,
    document_id: str,
    metadata: dict | None = None,
):
    """Extract and classify HTML financial tables while preserving displayed values."""
    metadata = dict(metadata or {})
    raw = source_html or ""
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    tables = extract_html_tables(raw)
    surrounding = normalize_text(metadata.get("title", ""))
    document_text = extract_visible_text(raw)
    metadata_text = normalize_text(f"{surrounding} {metadata.get('period_label', '')}")

    results = []
    for index, table in enumerate(tables):
        kind = classify_statement(table, surrounding)
        flat = " ".join(" ".join(row) for row in table)
        # Reporting dates and units often appear in page paragraphs outside tables.
        # Read visible document text as context; preserve source-rendered calendar text.
        context = f"{flat} {document_text} {metadata_text}"
        dates = _find_dates(context)
        unit = _find_unit(context)

        if kind == "unclassified":
            status = "unclassified"
        elif kind == "ambiguous":
            status = "ambiguous"
        else:
            status = "extracted"

        results.append({
            "document_id": str(document_id),
            "source_hash": digest,
            "company_id": metadata.get("company_id"),
            "instrument_id": metadata.get("instrument_id"),
            "statement_type": kind,
            "table_index": index,
            "table_title": metadata.get("title"),
            "period_label": metadata.get("period_label"),
            "reporting_date": dates[0] if len(dates) == 1 else None,
            "unit_label": unit,
            "extraction_status": status,
            "raw_table": table,
            "rows": _row_records(table),
        })

    return {
        "document_id": str(document_id),
        "source_hash": digest,
        "table_count": len(tables),
        "statements": results,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
    }


def persist_extraction(db_path, result):
    """Persist extracted tables and rows in the central SQLite database."""
    db_path = str(db_path)
    con = Database(db_path).connect()
    try:
        con.execute("PRAGMA foreign_keys=ON")
        with con:
            for statement in result["statements"]:
                con.execute("""
                    INSERT OR IGNORE INTO codal_extracted_statements (
                        document_id, source_hash, company_id, instrument_id,
                        statement_type, table_index, table_title, period_label,
                        reporting_date, unit_label, extraction_status,
                        raw_table_json, extracted_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    statement["document_id"],
                    statement["source_hash"],
                    statement.get("company_id"),
                    statement.get("instrument_id"),
                    statement["statement_type"],
                    statement["table_index"],
                    statement.get("table_title"),
                    statement.get("period_label"),
                    statement.get("reporting_date"),
                    statement.get("unit_label"),
                    statement["extraction_status"],
                    json.dumps(statement["raw_table"], ensure_ascii=False),
                    result["extracted_at"],
                ))

                parent = con.execute("""
                    SELECT id FROM codal_extracted_statements
                    WHERE document_id=? AND source_hash=? AND table_index=?
                """, (
                    statement["document_id"],
                    statement["source_hash"],
                    statement["table_index"],
                )).fetchone()

                if parent is None:
                    raise RuntimeError("Could not retrieve persisted statement")

                con.execute(
                    "DELETE FROM codal_extracted_statement_rows WHERE statement_id=?",
                    (parent[0],),
                )
                row_columns = {item[1] for item in con.execute(
                    "PRAGMA table_info(codal_extracted_statement_rows)"
                )}
                mapping_schema_ready = {
                    "source_label_normalized", "canonical_concept_id",
                    "canonical_mapping_status", "canonical_mapping_id"
                }.issubset(row_columns)
                if mapping_schema_ready:
                    from src.core.codal_concepts import normalize_label, resolve_label
                for row in statement["rows"]:
                    values_json = json.dumps(row["values"], ensure_ascii=False)
                    if mapping_schema_ready:
                        mapping = resolve_label(db_path, row["item_label"])
                        con.execute("""
                            INSERT INTO codal_extracted_statement_rows (
                                statement_id, row_index, item_label, item_code,
                                values_json, source_label_normalized,
                                canonical_concept_id, canonical_mapping_status,
                                canonical_mapping_id
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            parent[0], row["row_index"], row["item_label"],
                            row["item_code"], values_json,
                            normalize_label(row["item_label"]),
                            mapping["canonical_concept_id"],
                            mapping["mapping_status"], mapping["mapping_id"],
                        ))
                    else:
                        con.execute("""
                            INSERT INTO codal_extracted_statement_rows (
                                statement_id, row_index, item_label, item_code, values_json
                            ) VALUES (?, ?, ?, ?, ?)
                        """, (parent[0], row["row_index"], row["item_label"],
                              row["item_code"], values_json))
        return len(result["statements"])
    finally:
        con.close()


def extract_and_persist(source_html, document_id, db_path, metadata=None):
    result = extract_document(source_html, document_id, metadata)
    persist_extraction(db_path, result)
    return result
