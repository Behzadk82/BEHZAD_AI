import importlib.util
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "src/core/codal_financial_extractor.py"
spec = importlib.util.spec_from_file_location("codal_financial_extractor", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def test_persian_number_parsing_without_unit_conversion():
    assert mod.parse_numeric("۱٬۲۵۰") == 1250.0
    assert mod.parse_numeric("(۲۵۰)") == -250.0
    assert mod.parse_numeric("—") is None

def test_html_table_extraction():
    html = """
    <h2>صورت سود و زیان</h2>
    <table><caption>صورت سود و زیان</caption>
    <tr><th>شرح</th><th>۱۴۰۴</th></tr>
    <tr><td>درآمد عملیاتی</td><td>۱۲۵۰۰</td></tr>
    <tr><td>سود خالص</td><td>۲۵۰۰</td></tr>
    </table>
    """
    tables = mod.extract_html_tables(html)
    assert len(tables) == 1
    assert tables[0][1][0] == "درآمد عملیاتی"

def test_statement_classification():
    table = [
        ["شرح", "مبلغ"],
        ["درآمد عملیاتی", "100"],
        ["سود خالص", "20"],
    ]
    assert mod.classify_statement(table) == "income_statement"

def test_document_extraction_preserves_raw_values():
    html = """
    <table><tr><th>شرح</th><th>دوره</th></tr>
    <tr><td>دارایی</td><td>۱۰۰۰</td></tr>
    <tr><td>بدهی</td><td>۴۰۰</td></tr></table>
    """
    result = mod.extract_document(
        html, "TEST-DOC-1",
        {"company_id": "TEST-COMPANY", "title": "صورت وضعیت مالی"}
    )
    assert result["table_count"] == 1
    item = result["statements"][0]
    assert item["statement_type"] == "balance_sheet"
    assert item["rows"][0]["values"][0]["display_value"] == "۱۰۰۰"
    assert item["rows"][0]["values"][0]["numeric_value"] == 1000.0

def test_reporting_date_is_scalar_and_persistable(tmp_path):
    html = """
    <h2>صورت وضعیت مالی</h2>
    <p>دوره منتهی به ۱۴۰۴/۰۹/۳۰</p>
    <table><tr><th>شرح</th><th>مبلغ</th></tr>
    <tr><td>دارایی</td><td>۱۰۰۰</td></tr></table>
    """
    result = mod.extract_document(html, "DOC-DATE", {"title": "صورت وضعیت مالی"})
    assert result["statements"][0]["reporting_date"] == "1404/09/30"

    db = tmp_path / "date.sqlite3"
    con = sqlite3.connect(db)
    con.executescript("""
    CREATE TABLE codal_extracted_statements (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      document_id TEXT NOT NULL, source_hash TEXT NOT NULL,
      company_id TEXT, instrument_id TEXT, statement_type TEXT NOT NULL,
      table_index INTEGER NOT NULL, table_title TEXT, period_label TEXT,
      reporting_date TEXT, unit_label TEXT, extraction_status TEXT NOT NULL,
      raw_table_json TEXT NOT NULL, extracted_at TEXT NOT NULL,
      UNIQUE(document_id, source_hash, table_index)
    );
    CREATE TABLE codal_extracted_statement_rows (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      statement_id INTEGER NOT NULL, row_index INTEGER NOT NULL,
      item_label TEXT, item_code TEXT, values_json TEXT NOT NULL,
      FOREIGN KEY(statement_id) REFERENCES codal_extracted_statements(id)
    );
    """)
    con.close()
    assert mod.persist_extraction(db, result) == 1
    con = sqlite3.connect(db)
    stored = con.execute(
        "SELECT reporting_date FROM codal_extracted_statements"
    ).fetchone()[0]
    con.close()
    assert stored == "1404/09/30"


def test_persistence_in_central_database(tmp_path):
    db = tmp_path / "test.sqlite3"
    con = sqlite3.connect(db)
    con.executescript("""
    CREATE TABLE codal_extracted_statements (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      document_id TEXT NOT NULL, source_hash TEXT NOT NULL,
      company_id TEXT, instrument_id TEXT, statement_type TEXT NOT NULL,
      table_index INTEGER NOT NULL, table_title TEXT, period_label TEXT,
      reporting_date TEXT, unit_label TEXT, extraction_status TEXT NOT NULL,
      raw_table_json TEXT NOT NULL, extracted_at TEXT NOT NULL,
      UNIQUE(document_id, source_hash, table_index)
    );
    CREATE TABLE codal_extracted_statement_rows (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      statement_id INTEGER NOT NULL, row_index INTEGER NOT NULL,
      item_label TEXT, item_code TEXT, values_json TEXT NOT NULL,
      FOREIGN KEY(statement_id) REFERENCES codal_extracted_statements(id)
    );
    """)
    con.close()
    result = mod.extract_document(
        "<table><tr><td>درآمد عملیاتی</td><td>۱۰۰</td></tr></table>",
        "DOC-2", {"title": "صورت سود و زیان"}
    )
    assert mod.persist_extraction(db, result) == 1
    con = sqlite3.connect(db)
    count = con.execute(
        "SELECT COUNT(*) FROM codal_extracted_statement_rows"
    ).fetchone()[0]
    con.close()
    assert count > 0

def test_reporting_dates_are_not_parsed_as_financial_amounts():
    assert mod.parse_numeric("۱۴۰۴/۰۹/۳۰") is None
    assert mod.parse_numeric("2025-03-20") is None


def test_extraction_preserves_source_column_headers():
    html = """
    <table>
      <tr><th>شرح</th><th>دوره جاری</th><th>دوره قبل</th></tr>
      <tr><td>درآمد عملیاتی</td><td>۱۲۵۰۰</td><td>۹۰۰۰</td></tr>
    </table>
    """
    result = mod.extract_document(html, "DOC-COLUMNS", {"title": "صورت سود و زیان"})
    values = result["statements"][0]["rows"][0]["values"]
    assert values[0]["column_header"] == "دوره جاری"
    assert values[1]["column_header"] == "دوره قبل"
    assert values[0]["display_value"] == "۱۲۵۰۰"
    assert values[0]["numeric_value"] == 12500.0


def test_unit_is_not_inferred_from_financial_row_labels():
    html = """
    <p>صورت وضعیت مالی</p>
    <table>
      <tr><th>شرح</th><th>مبلغ</th></tr>
      <tr><td>تعداد سهام</td><td>۱۰۰۰</td></tr>
      <tr><td>درصد مالکیت</td><td>۲۵</td></tr>
    </table>
    """
    result = mod.extract_document(html, "DOC-UNIT-UNKNOWN", {"title": "صورت وضعیت مالی"})
    assert result["statements"][0]["unit_label"] is None


def test_explicit_statement_unit_is_preserved_without_conversion():
    html = """
    <p>ارقام به میلیون ریال</p>
    <table><tr><th>شرح</th><th>مبلغ</th></tr>
    <tr><td>درآمد عملیاتی</td><td>۱۲۵۰۰</td></tr></table>
    """
    result = mod.extract_document(html, "DOC-UNIT-EXPLICIT", {"title": "صورت سود و زیان"})
    statement = result["statements"][0]
    assert statement["unit_label"] == "میلیون ریال"
    assert statement["rows"][0]["values"][0]["numeric_value"] == 12500.0
