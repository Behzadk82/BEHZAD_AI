"""Evidence-preserving PDF/XLSX/XLS extraction for Codal documents.

No OCR, unit conversion, semantic row mapping, or company identity inference is
performed. Unsupported/scanned documents are explicitly marked as such.
"""
from __future__ import annotations

import hashlib
import io
import re
from datetime import datetime, timezone
from typing import Any

try:
    from .codal_financial_extractor import (
        classify_statement, normalize_text, parse_numeric, _find_dates,
        _find_unit, _row_records,
    )
except ImportError:  # direct import used by some Termux test runners
    from codal_financial_extractor import (
        classify_statement, normalize_text, parse_numeric, _find_dates,
        _find_unit, _row_records,
    )


def _text_rows(text: str) -> list[list[str]]:
    """Split extracted PDF text into conservative rows/cells.

    Only two-or-more whitespace characters delimit columns. If layout is not
    recoverable, the complete line remains a single cell; values are not guessed.
    """
    rows = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        cells = [part.strip() for part in re.split(r"\s{2,}|\t+", line) if part.strip()]
        rows.append(cells or [line])
    return rows


def _statement(document_id: str, digest: str, table: list[list[str]],
               metadata: dict[str, Any], index: int, title: str,
               period: str | None = None) -> dict[str, Any]:
    flat = " ".join(" ".join(str(c) for c in row) for row in table)
    context = f"{title} {metadata.get('title', '')}"
    kind = classify_statement(table, context)
    status = "extracted" if kind not in {"unclassified", "ambiguous"} else kind
    dates = _find_dates(flat + " " + context)
    return {
        "document_id": str(document_id), "source_hash": digest,
        "company_id": metadata.get("company_id"),
        "instrument_id": metadata.get("instrument_id"),
        "statement_type": kind, "table_index": index,
        "table_title": title or metadata.get("title"),
        "period_label": period or metadata.get("period_label"),
        "reporting_date": dates[0] if len(dates) == 1 else None,
        "unit_label": _find_unit(flat + " " + context),
        "extraction_status": status, "raw_table": table,
        "rows": _row_records(table),
    }


def extract_pdf(content: bytes, document_id: str, metadata: dict | None = None) -> dict:
    """Extract selectable text from PDF pages using pypdf; scanned PDFs need OCR."""
    metadata = dict(metadata or {})
    digest = hashlib.sha256(content).hexdigest()
    # Validate the file signature before checking optional parser dependencies.
    # Invalid input is a parse error even on minimal installations without pypdf.
    if not content.startswith(b"%PDF-"):
        return _result(document_id, digest, [], "parse_error", "InvalidPDFHeader")
    try:
        from pypdf import PdfReader
    except ImportError:
        return _result(document_id, digest, [], "dependency_missing", "pypdf")
    try:
        reader = PdfReader(io.BytesIO(content), strict=False)
        statements = []
        pages_without_text = []
        for page_no, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if not text.strip():
                pages_without_text.append(page_no)
                continue
            rows = _text_rows(text)
            if rows:
                statements.append(_statement(
                    document_id, digest, rows, metadata, len(statements),
                    f"{metadata.get('title') or 'PDF page'} — page {page_no}",
                    metadata.get("period_label"),
                ))
        if not statements:
            status = "needs_ocr" if pages_without_text else "no_extractable_text"
        else:
            status = "extracted" if not pages_without_text else "partial_needs_ocr"
        result = _result(document_id, digest, statements, status, None)
        result["page_count"] = len(reader.pages)
        result["pages_without_text"] = pages_without_text
        return result
    except Exception as exc:
        return _result(document_id, digest, [], "parse_error", type(exc).__name__)


def extract_xlsx(content: bytes, document_id: str, metadata: dict | None = None) -> dict:
    """Extract workbook cell values without evaluating formulas or inferring units."""
    metadata = dict(metadata or {})
    digest = hashlib.sha256(content).hexdigest()
    try:
        from openpyxl import load_workbook
    except ImportError:
        return _result(document_id, digest, [], "dependency_missing", "openpyxl")
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=False)
        statements = []
        for sheet in workbook.worksheets:
            rows = []
            for row in sheet.iter_rows(values_only=True):
                cells = ["" if value is None else str(value) for value in row]
                while cells and cells[-1] == "":
                    cells.pop()
                if any(cells):
                    rows.append(cells)
            if rows:
                statements.append(_statement(
                    document_id, digest, rows, metadata, len(statements),
                    sheet.title, metadata.get("period_label"),
                ))
        workbook.close()
        return _result(document_id, digest, statements,
                       "extracted" if statements else "no_data", None)
    except Exception as exc:
        return _result(document_id, digest, [], "parse_error", type(exc).__name__)


def extract_xls(content: bytes, document_id: str, metadata: dict | None = None) -> dict:
    """Extract legacy XLS when xlrd is installed; never silently treat as XLSX."""
    metadata = dict(metadata or {})
    digest = hashlib.sha256(content).hexdigest()
    try:
        import xlrd
    except ImportError:
        return _result(document_id, digest, [], "dependency_missing", "xlrd")
    try:
        book = xlrd.open_workbook(file_contents=content, on_demand=True)
        statements = []
        for sheet in book.sheets():
            rows = []
            for row_index in range(sheet.nrows):
                cells = [str(value) if value is not None else "" for value in sheet.row_values(row_index)]
                while cells and cells[-1] == "":
                    cells.pop()
                if any(cells):
                    rows.append(cells)
            if rows:
                statements.append(_statement(document_id, digest, rows, metadata,
                                             len(statements), sheet.name,
                                             metadata.get("period_label")))
        book.release_resources()
        return _result(document_id, digest, statements,
                       "extracted" if statements else "no_data", None)
    except Exception as exc:
        return _result(document_id, digest, [], "parse_error", type(exc).__name__)


def extract_binary_document(content: bytes, filename: str, document_id: str,
                            metadata: dict | None = None) -> dict:
    """Dispatch by file extension; unsupported formats are explicit."""
    suffix = (filename or "").lower().rsplit(".", 1)[-1] if "." in (filename or "") else ""
    if suffix == "pdf":
        return extract_pdf(content, document_id, metadata)
    if suffix == "xlsx":
        return extract_xlsx(content, document_id, metadata)
    if suffix == "xls":
        return extract_xls(content, document_id, metadata)
    return _result(document_id, hashlib.sha256(content).hexdigest(), [],
                   "unsupported_format", suffix or None)


def _result(document_id, digest, statements, status, detail):
    return {
        "document_id": str(document_id), "source_hash": digest,
        "table_count": len(statements), "statements": statements,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "document_status": status, "status_detail": detail,
    }


def extract_and_persist_binary(content: bytes, filename: str, document_id: str,
                              db_path, metadata: dict | None = None) -> dict:
    """Extract a binary Codal file and persist only its extracted statements.

    Document-level status (e.g. needs_ocr/dependency_missing) remains in the
    returned result; only actual statement rows enter the central DB.
    """
    result = extract_binary_document(content, filename, document_id, metadata)
    if result["statements"]:
        try:
            from .codal_financial_extractor import persist_extraction
        except ImportError:
            from codal_financial_extractor import persist_extraction
        persist_extraction(db_path, result)
    return result
