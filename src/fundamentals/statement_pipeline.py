"""Structured financial-statement extraction adapters; no source data is invented."""
from __future__ import annotations
import csv, io, json, re, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

class StatementExtractionError(ValueError):
    pass

SUPPORTED_FORMATS = {
    ".csv": "native_csv", ".json": "native_json", ".xlsx": "ooxml_xlsx",
    ".xls": "optional_xlrd", ".pdf": "optional_pypdf_text",
}

def _text(value):
    return "" if value is None else str(value).strip()

def extract_statement_file(path, *, document_id, source_uri=None):
    """Extract rows from CSV/JSON/XLSX and text PDFs when pypdf is installed.

    Scanned PDFs and legacy XLS require OCR/xlrd and are reported explicitly;
    they are never silently treated as successfully extracted.
    """
    p = Path(path)
    ext = p.suffix.lower()
    if ext not in SUPPORTED_FORMATS:
        raise StatementExtractionError(f"unsupported file extension: {ext}")
    if not p.is_file():
        raise StatementExtractionError(f"file not found: {p}")
    if ext == ".csv":
        with p.open("r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        status = "extracted" if rows else "empty"
    elif ext == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("rows", data.get("items", []))
        if not isinstance(data, list) or any(not isinstance(x, dict) for x in data):
            raise StatementExtractionError("JSON must contain a list of row objects")
        rows, status = data, "extracted" if data else "empty"
    elif ext == ".xlsx":
        rows = _read_xlsx_first_sheet(p)
        status = "extracted" if rows else "empty"
    elif ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            return {"document_id": document_id, "source_uri": source_uri,
                    "format": ext, "status": "awaiting_dependency",
                    "dependency": "pypdf", "rows": [],
                    "limitation": "PDF text extraction requires pypdf; scanned PDFs also require OCR."}
        reader = PdfReader(str(p))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages)
        if not text.strip():
            return {"document_id": document_id, "source_uri": source_uri,
                    "format": ext, "status": "awaiting_ocr",
                    "rows": [], "page_count": len(pages),
                    "limitation": "No embedded text detected; OCR is required."}
        return {"document_id": document_id, "source_uri": source_uri,
                "format": ext, "status": "text_extracted_review_required",
                "rows": [], "page_count": len(pages), "text": text,
                "limitation": "Text is preserved; table-to-row parsing requires document-specific layout validation."}
    else:  # legacy .xls
        try:
            import xlrd
        except ImportError:
            return {"document_id": document_id, "source_uri": source_uri,
                    "format": ext, "status": "awaiting_dependency",
                    "dependency": "xlrd", "rows": [],
                    "limitation": "Legacy XLS extraction requires xlrd."}
        book = xlrd.open_workbook(str(p)); sheet = book.sheet_by_index(0)
        values = [[sheet.cell_value(r, c) for c in range(sheet.ncols)] for r in range(sheet.nrows)]
        rows = _matrix_to_dicts(values); status = "extracted" if rows else "empty"
    return {"document_id": document_id, "source_uri": source_uri,
            "format": ext, "status": status, "rows": rows,
            "row_count": len(rows), "extractor": SUPPORTED_FORMATS[ext]}

def _matrix_to_dicts(matrix):
    if not matrix: return []
    headers = [_text(x) or f"column_{i+1}" for i, x in enumerate(matrix[0])]
    return [dict(zip(headers, row)) for row in matrix[1:] if any(_text(x) for x in row)]

def _read_xlsx_first_sheet(path):
    """Minimal OOXML reader using the standard library (values, not formulas)."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
          "rel": "http://schemas.openxmlformats.org/package/2006/relationships"}
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        if "xl/workbook.xml" not in names: raise StatementExtractionError("invalid XLSX workbook")
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        relmap = {x.attrib["Id"]: x.attrib["Target"] for x in rels}
        sheet = wb.find("m:sheets/m:sheet", ns)
        if sheet is None: return []
        target = relmap.get(sheet.attrib.get("{"+ns["r"]+"}id"))
        if not target: raise StatementExtractionError("first worksheet relationship missing")
        sheet_path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        if sheet_path not in names: raise StatementExtractionError("worksheet XML missing")
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", ns): shared.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))
        root = ET.fromstring(z.read(sheet_path))
        matrix = []
        for row in root.findall(".//m:sheetData/m:row", ns):
            cells = {}
            for cell in row.findall("m:c", ns):
                ref = cell.attrib.get("r", "")
                col = re.match(r"([A-Z]+)", ref)
                if not col: continue
                idx = 0
                for ch in col.group(1): idx = idx*26 + ord(ch)-64
                idx -= 1
                val = cell.find("m:v", ns)
                value = val.text if val is not None else ""
                if cell.attrib.get("t") == "s" and value != "": value = shared[int(value)]
                elif cell.attrib.get("t") == "inlineStr":
                    inline = cell.find("m:is", ns); value = "".join(t.text or "" for t in inline.findall(".//m:t", ns)) if inline is not None else ""
                cells[idx] = value
            if cells:
                line = [cells.get(i, "") for i in range(max(cells)+1)]
                matrix.append(line)
        return _matrix_to_dicts(matrix)
