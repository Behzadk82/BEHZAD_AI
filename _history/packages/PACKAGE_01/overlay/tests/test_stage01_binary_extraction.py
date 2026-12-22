import importlib.util
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src/core"))
MODULE = ROOT / "src/core/codal_binary_extractor.py"
spec = importlib.util.spec_from_file_location("codal_binary_extractor", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_xlsx_extracts_sheets_and_preserves_values_and_formula():
    import pytest
    Workbook = pytest.importorskip("openpyxl").Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "صورت سود و زیان"
    ws.append(["شرح", "مبلغ"])
    ws.append(["درآمد عملیاتی", 1250])
    ws.append(["سود خالص", "=B2*0.2"])
    data = io.BytesIO()
    wb.save(data)
    result = mod.extract_xlsx(data.getvalue(), "DOC-XLSX", {"title": "صورت سود و زیان"})
    assert result["document_status"] == "extracted"
    assert result["table_count"] == 1
    rows = result["statements"][0]["rows"]
    assert rows[0]["item_label"] == "درآمد عملیاتی"
    assert rows[0]["values"][0]["display_value"] == "1250"
    assert rows[1]["values"][0]["display_value"] == "=B2*0.2"


def test_xlsx_does_not_infer_unit_or_company_identity():
    import pytest
    Workbook = pytest.importorskip("openpyxl").Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(["شرح", "مبلغ"])
    ws.append(["دارایی", 500])
    data = io.BytesIO()
    wb.save(data)
    statement = mod.extract_xlsx(data.getvalue(), "DOC-2")["statements"][0]
    assert statement["unit_label"] is None
    assert statement["company_id"] is None
    assert statement["instrument_id"] is None


def test_pdf_extraction_or_explicit_dependency_status():
    import pytest
    pytest.importorskip("pypdf")
    canvas_module = pytest.importorskip("reportlab.pdfgen.canvas")
    canvas = canvas_module.Canvas
    data = io.BytesIO()
    c = canvas(data)
    c.drawString(40, 800, "صورت سود و زيان")
    c.drawString(40, 780, "درآمد عملیاتی     1250")
    c.drawString(40, 760, "سود خالص     250")
    c.save()
    result = mod.extract_pdf(data.getvalue(), "DOC-PDF", {"title": "صورت سود و زیان"})
    assert result["document_status"] in {"extracted", "dependency_missing"}
    if result["document_status"] == "extracted":
        assert result["table_count"] == 1
        assert result["statements"][0]["raw_table"]


def test_dispatch_rejects_unknown_format():
    result = mod.extract_binary_document(b"abc", "statement.doc", "DOC-3")
    assert result["document_status"] == "unsupported_format"
    assert result["table_count"] == 0


def test_scanned_or_empty_pdf_is_not_reported_as_success():
    result = mod.extract_pdf(b"not a pdf", "DOC-BAD")
    assert result["document_status"] == "parse_error"
