from __future__ import annotations

import sqlite3

from scripts.db01_read_only_inventory import inspect_database


def test_inventory_reports_tables_columns_rows_foreign_keys_and_indexes(tmp_path):
    db_path = tmp_path / "sample.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE companies (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL
        );
        CREATE TABLE instruments (
            id INTEGER PRIMARY KEY,
            company_id INTEGER NOT NULL REFERENCES companies(id),
            symbol TEXT NOT NULL
        );
        CREATE INDEX ix_instruments_symbol ON instruments(symbol);
        INSERT INTO companies(name) VALUES ('Example');
        INSERT INTO instruments(company_id, symbol) VALUES (1, 'TEST');
    """)
    conn.commit()
    conn.close()

    report = inspect_database(db_path)
    assert report["summary"]["table_count"] == 2
    assert report["summary"]["total_rows"] == 2
    assert report["summary"]["empty_table_count"] == 0
    instrument = next(t for t in report["tables"] if t["name"] == "instruments")
    assert {c["name"] for c in instrument["columns"]} == {"id", "company_id", "symbol"}
    assert instrument["foreign_keys"][0]["table"] == "companies"
    assert any(i["name"] == "ix_instruments_symbol" for i in instrument["indexes"])
    assert report["integrity"]["quick_check_ok"] is True
    assert report["integrity"]["foreign_key_violation_count"] == 0


def test_inventory_identifies_empty_tables_and_missing_primary_keys(tmp_path):
    db_path = tmp_path / "sample.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.executescript("CREATE TABLE empty_table (value TEXT); CREATE TABLE populated (id INTEGER PRIMARY KEY); INSERT INTO populated DEFAULT VALUES;")
    conn.commit()
    conn.close()

    report = inspect_database(db_path)
    assert report["summary"]["empty_table_count"] == 1
    assert "empty_table" in report["summary"]["tables_without_primary_key"]


def test_inventory_is_explicitly_read_only_and_does_not_change_rows(tmp_path):
    db_path = tmp_path / "sample.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, value TEXT)")
    conn.execute("INSERT INTO sample(value) VALUES ('preserve-me')")
    conn.commit()
    before = conn.execute("SELECT COUNT(*) FROM sample").fetchone()[0]
    conn.close()

    report = inspect_database(db_path)
    conn = sqlite3.connect(db_path)
    after = conn.execute("SELECT COUNT(*) FROM sample").fetchone()[0]
    conn.close()

    assert before == after == 1
    assert report["safety"]["database_open_mode"] == "read-only"
    assert report["safety"]["schema_changed"] is False
    assert report["safety"]["database_rows_modified"] is False
