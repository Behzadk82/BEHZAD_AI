from __future__ import annotations

import io
import sys
import types
import unittest
import zipfile
from unittest.mock import patch

from src.data.codal_attachments import extract_attachment


class FakeSheet:
    name = "صورت مالی"
    nrows = 2
    ncols = 2

    def cell_value(self, row, col):
        return [["شرح", "۱۴۰۴"], ["دارایی", 1250]][row][col]


class FakeWorkbook:
    def __init__(self):
        self.released = False

    def sheets(self):
        return [FakeSheet()]

    def release_resources(self):
        self.released = True


class CodalAttachmentTests(unittest.TestCase):
    def test_xlsx_extraction_preserves_cells_without_unit_conversion(self):
        content = io.BytesIO()
        with zipfile.ZipFile(content, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "xl/workbook.xml",
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                '<sheets><sheet name="Balance" sheetId="1" r:id="rId1"/></sheets></workbook>',
            )
            archive.writestr(
                "xl/_rels/workbook.xml.rels",
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Target="worksheets/sheet1.xml" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"/>'
                '</Relationships>',
            )
            archive.writestr(
                "xl/worksheets/sheet1.xml",
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>شرح</t></is></c>'
                '<c r="B1"><v>1404</v></c></row></sheetData></worksheet>',
            )
        result = extract_attachment({"kind": "xlsx", "content": content.getvalue()})
        self.assertEqual(result["status"], "extracted")
        self.assertEqual(result["row_count"], 1)
        self.assertEqual(result["sheets"][0]["rows"][0], ["شرح", "1404"])
        self.assertFalse(result["unit_conversion"])
        self.assertFalse(result["canonical_mapping"])

    def test_legacy_xls_extraction_uses_optional_xlrd_adapter(self):
        workbook = FakeWorkbook()
        fake_xlrd = types.SimpleNamespace(
            open_workbook=lambda **kwargs: workbook
        )
        with patch.dict(sys.modules, {"xlrd": fake_xlrd}):
            result = extract_attachment({
                "kind": "xls",
                "content": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1payload",
            })
        self.assertEqual(result["status"], "extracted")
        self.assertEqual(result["sheets"][0]["rows"][1], ["دارایی", 1250])
        self.assertFalse(result["unit_conversion"])
        self.assertTrue(workbook.released)

    def test_legacy_xls_reports_missing_optional_dependency(self):
        with patch.dict(sys.modules, {"xlrd": None}):
            result = extract_attachment({
                "kind": "xls",
                "content": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1payload",
            })
        self.assertEqual(result["status"], "awaiting_dependency")
        self.assertEqual(result["dependency"], "xlrd")


if __name__ == "__main__":
    unittest.main()
