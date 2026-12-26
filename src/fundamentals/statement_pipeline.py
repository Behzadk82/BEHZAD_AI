"""Bounded structured financial-statement extraction; source data is never invented."""
from __future__ import annotations

import csv
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


class StatementExtractionError(ValueError):
    pass


SUPPORTED_FORMATS = {
    ".csv": "native_csv", ".json": "native_json", ".xlsx": "ooxml_xlsx",
    ".xls": "optional_xlrd", ".pdf": "optional_pypdf_text",
}
DEFAULT_MAX_FILE_BYTES = 50 * 1024 * 1024
DEFAULT_MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
DEFAULT_MAX_ROWS = 200_000
DEFAULT_MAX_PDF_PAGES = 1_000


def _text(value):
    return "" if value is None else str(value).strip()


def _positive_limit(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise StatementExtractionError(f"{name} must be a positive integer")


def _check_row_limit(rows, max_rows):
    if len(rows) > max_rows:
        raise StatementExtractionError("statement row count exceeds configured limit")
    return rows


def extract_statement_file(
    path, *, document_id, source_uri=None,
    max_file_bytes=DEFAULT_MAX_FILE_BYTES,
    max_uncompressed_bytes=DEFAULT_MAX_UNCOMPRESSED_BYTES,
    max_rows=DEFAULT_MAX_ROWS,
    max_pdf_pages=DEFAULT_MAX_PDF_PAGES,
):
    """Extract CSV/JSON/XLSX and text PDFs within explicit resource limits.

    Scanned PDFs and legacy XLS without xlrd remain explicit awaiting states.
    XLSX archive expansion, source file size, row count and PDF page count are
    bounded before potentially expensive parsing.
    """
    for value, name in (
        (max_file_bytes, "max_file_bytes"),
        (max_uncompressed_bytes, "max_uncompressed_bytes"),
        (max_rows, "max_rows"),
        (max_pdf_pages, "max_pdf_pages"),
    ):
        _positive_limit(value, name)

    p = Path(path)
    ext = p.suffix.lower()
    if ext not in SUPPORTED_FORMATS:
        raise StatementExtractionError(f"unsupported file extension: {ext}")
    if not p.is_file():
        raise StatementExtractionError(f"file not found: {p}")
    if p.stat().st_size > max_file_bytes:
        raise StatementExtractionError("statement file exceeds configured size limit")

    if ext == ".csv":
        rows = []
        with p.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            for row in reader:
                rows.append(row)
                if len(rows) > max_rows:
                    raise StatementExtractionError("statement row count exceeds configured limit")
        status = "extracted" if rows else "empty"
    elif ext == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("rows", data.get("items", []))
        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            raise StatementExtractionError("JSON must contain a list of row objects")
        rows = _check_row_limit(data, max_rows)
        status = "extracted" if rows else "empty"
    elif ext == ".xlsx":
        rows = _read_xlsx_first_sheet(
            p, max_uncompressed_bytes=max_uncompressed_bytes, max_rows=max_rows
        )
        status = "extracted" if rows else "empty"
    elif ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            return {
                "document_id": document_id, "source_uri": source_uri,
                "format": ext, "status": "awaiting_dependency",
                "dependency": "pypdf", "rows": [],
                "limitation": "PDF text extraction requires pypdf; scanned PDFs also require OCR.",
            }
        reader = PdfReader(str(p))
        if len(reader.pages) > max_pdf_pages:
            raise StatementExtractionError("PDF page count exceeds configured limit")
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages)
        if not text.strip():
            return {
                "document_id": document_id, "source_uri": source_uri,
                "format": ext, "status": "awaiting_ocr",
                "rows": [], "page_count": len(pages),
                "limitation": "No embedded text detected; OCR is required.",
            }
        return {
            "document_id": document_id, "source_uri": source_uri,
            "format": ext, "status": "text_extracted_review_required",
            "rows": [], "page_count": len(pages), "text": text,
            "limitation": "Text is preserved; table-to-row parsing requires document-specific layout validation.",
        }
    else:
        try:
            import xlrd
        except ImportError:
            return {
                "document_id": document_id, "source_uri": source_uri,
                "format": ext, "status": "awaiting_dependency",
                "dependency": "xlrd", "rows": [],
                "limitation": "Legacy XLS extraction requires xlrd.",
            }
        book = xlrd.open_workbook(str(p))
        sheet = book.sheet_by_index(0)
        if sheet.nrows > max_rows + 1:
            raise StatementExtractionError("statement row count exceeds configured limit")
        values = [
            [sheet.cell_value(row, col) for col in range(sheet.ncols)]
            for row in range(sheet.nrows)
        ]
        rows = _matrix_to_dicts(values)
        status = "extracted" if rows else "empty"

    return {
        "document_id": document_id, "source_uri": source_uri,
        "format": ext, "status": status, "rows": rows,
        "row_count": len(rows), "extractor": SUPPORTED_FORMATS[ext],
    }


def _matrix_to_dicts(matrix):
    if not matrix:
        return []
    headers = [_text(value) or f"column_{index + 1}" for index, value in enumerate(matrix[0])]
    return [
        dict(zip(headers, row))
        for row in matrix[1:]
        if any(_text(value) for value in row)
    ]


def _read_xlsx_first_sheet(
    path, *, max_uncompressed_bytes=DEFAULT_MAX_UNCOMPRESSED_BYTES,
    max_rows=DEFAULT_MAX_ROWS,
):
    """Minimal OOXML reader with archive expansion and row-count bounds."""
    ns = {
        "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
        "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    }
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if sum(item.file_size for item in infos) > max_uncompressed_bytes:
            raise StatementExtractionError("XLSX uncompressed archive exceeds configured limit")
        names = {item.filename for item in infos}
        if "xl/workbook.xml" not in names:
            raise StatementExtractionError("invalid XLSX workbook")
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        relmap = {item.attrib["Id"]: item.attrib["Target"] for item in relationships}
        sheet = workbook.find("m:sheets/m:sheet", ns)
        if sheet is None:
            return []
        target = relmap.get(sheet.attrib.get("{" + ns["r"] + "}id"))
        if not target:
            raise StatementExtractionError("first worksheet relationship missing")
        sheet_path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        if sheet_path not in names:
            raise StatementExtractionError("worksheet XML missing")

        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in root.findall("m:si", ns):
                shared.append("".join(node.text or "" for node in item.findall(".//m:t", ns)))

        root = ET.fromstring(archive.read(sheet_path))
        matrix = []
        for row in root.findall(".//m:sheetData/m:row", ns):
            cells = {}
            for cell in row.findall("m:c", ns):
                reference = cell.attrib.get("r", "")
                column = re.match(r"([A-Z]+)", reference)
                if not column:
                    continue
                index = 0
                for char in column.group(1):
                    index = index * 26 + ord(char) - 64
                index -= 1
                value_node = cell.find("m:v", ns)
                value = value_node.text if value_node is not None else ""
                if cell.attrib.get("t") == "s" and value != "":
                    try:
                        value = shared[int(value)]
                    except (ValueError, IndexError) as exc:
                        raise StatementExtractionError("invalid XLSX shared-string reference") from exc
                elif cell.attrib.get("t") == "inlineStr":
                    inline = cell.find("m:is", ns)
                    value = "".join(node.text or "" for node in inline.findall(".//m:t", ns)) if inline is not None else ""
                cells[index] = value
            if cells:
                matrix.append([cells.get(index, "") for index in range(max(cells) + 1)])
                if len(matrix) > max_rows + 1:
                    raise StatementExtractionError("statement row count exceeds configured limit")
        return _matrix_to_dicts(matrix)
