import io
import unittest
import zipfile
from unittest.mock import patch

from src.data.codal_attachments import extract_xlsx, extract_pdf, extract_attachment
from src.data.providers import CodalSearchProvider, RssFeedProvider


def make_xlsx():
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('xl/workbook.xml', '''<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="صورت مالی" sheetId="1" r:id="rId1"/></sheets></workbook>''')
        z.writestr('xl/_rels/workbook.xml.rels', '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>''')
        z.writestr('xl/worksheets/sheet1.xml', '''<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>شرح</t></is></c><c r="B1"><v>1250</v></c></row></sheetData></worksheet>''')
    return out.getvalue()


class Stage01CodalAttachmentTests(unittest.TestCase):
    def test_xlsx_extracts_raw_cells_without_conversion(self):
        result = extract_xlsx(make_xlsx())
        self.assertEqual(result['status'], 'extracted')
        self.assertEqual(result['sheet_count'], 1)
        self.assertEqual(result['sheets'][0]['rows'][0], ['شرح', '1250'])
        self.assertFalse(result['unit_conversion'])
        self.assertFalse(result['canonical_mapping'])

    def test_xlsx_rejects_unsafe_member_path(self):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("xl/workbook.xml", "<workbook/>")
            archive.writestr("../outside.xml", "unsafe")
        with self.assertRaisesRegex(ValueError, "unsafe member path"):
            extract_xlsx(out.getvalue())

    def test_xlsx_rejects_excessive_compression_ratio(self):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("xl/workbook.xml", "A" * (8 * 1024 * 1024))
        with self.assertRaisesRegex(ValueError, "compression ratio limit"):
            extract_xlsx(out.getvalue())

    def test_xlsx_requires_positive_integer_limits(self):
        with self.assertRaisesRegex(ValueError, "positive integers"):
            extract_xlsx(make_xlsx(), max_sheets=0)

    def test_invalid_xlsx_rejected(self):
        with self.assertRaises(ValueError):
            extract_xlsx(b'not an xlsx')

    def test_pdf_without_dependency_is_explicit(self):
        result = extract_pdf(b'%PDF-1.4 test')
        self.assertIn(result['status'], ('awaiting_dependency', 'extracted', 'no_text_layer', 'parse_failed'))
        self.assertEqual(result['format'], 'pdf')

    def test_codal_attachment_host_allowlist(self):
        provider = CodalSearchProvider()
        with self.assertRaises(ValueError):
            provider.fetch_document_attachment('https://example.com/file.pdf')

    def test_rss_rejects_invalid_scheme(self):
        with self.assertRaises(ValueError):
            RssFeedProvider().fetch('file:///etc/passwd')

    def test_rss_parses_atom_link_and_limits_items(self):
        xml = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>News</title><link href="https://example.org/a"/><updated>2026-12-11</updated><summary>Body</summary></entry></feed>'''
        class Response:
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def read(self, n=-1): return xml[:n]
            def geturl(self): return 'https://example.org/feed.xml'
        class Opener:
            def open(self, request, timeout):
                return Response()
        with patch('socket.getaddrinfo', return_value=[
            (__import__('socket').AF_INET, __import__('socket').SOCK_STREAM, 6, '', ('93.184.216.34', 80))
        ]), patch('urllib.request.build_opener', return_value=Opener()):
            rows = RssFeedProvider().fetch('https://example.org/feed.xml', max_items=1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['url'], 'https://example.org/a')
        self.assertEqual(rows[0]['title'], 'News')


if __name__ == '__main__':
    unittest.main()
