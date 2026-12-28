"""Safe extraction helpers for Codal PDF and spreadsheet attachments.

Raw source bytes are retained by the caller. No unit conversion or financial
canonicalization is performed here.
"""
from __future__ import annotations
import io, re, zipfile
import xml.etree.ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "p": "http://schemas.openxmlformats.org/package/2006/relationships"}

def _validate_xlsx_archive(zf, *, max_members=2000,
                            max_member_bytes=64 * 1024 * 1024,
                            max_total_bytes=128 * 1024 * 1024,
                            max_compression_ratio=1000):
    infos = zf.infolist()
    if len(infos) > max_members:
        raise ValueError("XLSX archive member limit exceeded")
    names = set()
    folded = set()
    total = 0
    for info in infos:
        name = info.filename
        if (
            not isinstance(name, str) or not name or "\\" in name
            or "\x00" in name or name.startswith("/")
            or any(part == ".." for part in name.split("/"))
        ):
            raise ValueError("XLSX archive contains an unsafe member path")
        normalized = name.rstrip("/")
        if not normalized:
            raise ValueError("XLSX archive contains an invalid root member")
        if normalized.casefold() in folded:
            raise ValueError("XLSX archive contains colliding member paths")
        folded.add(normalized.casefold())
        if info.is_dir():
            continue
        if info.flag_bits & 0x1:
            raise ValueError("Encrypted XLSX members are not supported")
        mode = (info.external_attr >> 16) & 0xFFFF
        if mode and (mode & 0o170000) == 0o120000:
            raise ValueError("XLSX symlink members are not supported")
        if info.file_size < 0 or info.file_size > max_member_bytes:
            raise ValueError("XLSX member size limit exceeded")
        total += info.file_size
        if total > max_total_bytes:
            raise ValueError("XLSX total uncompressed size limit exceeded")
        if info.file_size:
            if info.compress_size <= 0 or info.file_size / info.compress_size > max_compression_ratio:
                raise ValueError("XLSX compression ratio limit exceeded")
        names.add(normalized)
    return names


def extract_xlsx(content: bytes, max_sheets: int = 100, max_rows: int = 200000):
    if not isinstance(content, (bytes, bytearray)) or not bytes(content).startswith(b"PK\x03\x04"):
        raise ValueError("Input is not an XLSX ZIP package")
    if (
        isinstance(max_sheets, bool) or not isinstance(max_sheets, int) or max_sheets < 1
        or isinstance(max_rows, bool) or not isinstance(max_rows, int) or max_rows < 1
    ):
        raise ValueError("XLSX extraction limits must be positive integers")
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        names = _validate_xlsx_archive(zf)
        if "xl/workbook.xml" not in names:
            raise ValueError("XLSX workbook.xml is missing")
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.findall(".//m:t", NS)))
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = {}
        if "xl/_rels/workbook.xml.rels" in names:
            rr = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            rels = {r.attrib.get("Id"): r.attrib.get("Target", "") for r in rr}
        sheets = []
        total_rows = 0
        for sh in wb.findall("m:sheets/m:sheet", NS)[:max_sheets]:
            target = rels.get(sh.attrib.get("{" + NS["r"] + "}id"), "")
            if not target: continue
            path = target.lstrip("/") if target.startswith("/") else "xl/" + target
            path = re.sub(r"^xl/\./", "xl/", path)
            if path not in names: continue
            root = ET.fromstring(zf.read(path)); rows = []
            for row in root.findall(".//m:sheetData/m:row", NS):
                vals = []
                for cell in row.findall("m:c", NS):
                    v = cell.find("m:v", NS); value = v.text if v is not None else ""
                    if cell.attrib.get("t") == "s" and value:
                        try: value = shared[int(value)]
                        except (ValueError, IndexError): value = ""
                    elif cell.attrib.get("t") == "inlineStr":
                        value = "".join(t.text or "" for t in cell.findall(".//m:t", NS))
                    vals.append(value)
                rows.append(vals); total_rows += 1
                if total_rows > max_rows: raise ValueError("XLSX row limit exceeded")
            sheets.append({"name": sh.attrib.get("name", ""), "rows": rows})
        return {"status": "extracted", "format": "xlsx", "sheets": sheets,
                "sheet_count": len(sheets), "row_count": total_rows,
                "unit_conversion": False, "canonical_mapping": False}

def extract_pdf(content: bytes):
    if not isinstance(content, (bytes, bytearray)) or not bytes(content).startswith(b"%PDF-"):
        raise ValueError("Input is not a PDF")
    try:
        from pypdf import PdfReader
    except ImportError:
        return {"status": "awaiting_dependency", "format": "pdf",
                "dependency": "pypdf", "text": None, "page_count": None}
    try:
        reader = PdfReader(io.BytesIO(content), strict=False)
        pages = [page.extract_text() or "" for page in reader.pages]
        return {"status": "extracted" if any(pages) else "no_text_layer",
                "format": "pdf", "page_count": len(pages), "text": "\n".join(pages)}
    except Exception as exc:
        return {"status": "parse_failed", "format": "pdf",
                "error_type": type(exc).__name__, "text": None}

def extract_xls(content: bytes, max_sheets: int = 100, max_rows: int = 200000):
    """Extract legacy XLS workbooks when optional xlrd is installed."""
    if not isinstance(content, (bytes, bytearray)) or not bytes(content).startswith(
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    ):
        raise ValueError("Input is not an XLS compound document")
    try:
        import xlrd
    except ImportError:
        return {"status": "awaiting_dependency", "format": "xls",
                "dependency": "xlrd", "sheets": None}
    workbook = xlrd.open_workbook(file_contents=bytes(content), on_demand=True)
    try:
        sheets, total_rows = [], 0
        for sheet in workbook.sheets()[:max_sheets]:
            rows = []
            for row_index in range(sheet.nrows):
                rows.append([
                    sheet.cell_value(row_index, col_index)
                    for col_index in range(sheet.ncols)
                ])
                total_rows += 1
                if total_rows > max_rows:
                    raise ValueError("XLS row limit exceeded")
            sheets.append({"name": sheet.name, "rows": rows})
        return {
            "status": "extracted" if sheets else "empty_workbook",
            "format": "xls", "sheets": sheets,
            "sheet_count": len(sheets), "row_count": total_rows,
            "unit_conversion": False, "canonical_mapping": False,
        }
    finally:
        workbook.release_resources()


def extract_attachment(attachment: dict):
    kind = attachment.get("kind")
    if kind == "xlsx": return extract_xlsx(attachment.get("content", b""))
    if kind == "pdf": return extract_pdf(attachment.get("content", b""))
    if kind == "xls": return extract_xls(attachment.get("content", b""))
    return {"status": "unsupported_format", "format": kind}
