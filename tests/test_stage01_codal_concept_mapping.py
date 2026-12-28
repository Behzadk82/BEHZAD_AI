import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from src.core.database import Database
from src.core.codal_concepts import (
    normalize_label, register_concept, register_label_mapping,
    resolve_label, apply_existing_mappings,
)
from src.core.codal_financial_extractor import extract_and_persist

ROOT = Path(__file__).resolve().parents[1]


class CodalConceptMappingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / 'central.sqlite3'
        Database(self.db).initialize(ROOT / 'database' / 'schema')

    def tearDown(self):
        self.temp.cleanup()

    def test_persian_normalization_is_exact_and_conservative(self):
        self.assertEqual(normalize_label('جمع\nدارایی‌ها'), normalize_label('جمع دارایی\nها'))
        self.assertNotEqual(normalize_label('دارایی'), normalize_label('بدهی'))

    def test_database_gateway_object_is_supported_and_resolution_is_read_only(self):
        database = Database(self.db)
        register_concept(database, 'ASSETS_TOTAL', canonical_name='Total assets',
                         statement_type='balance_sheet', definition='Total assets',
                         reference='taxonomy-ref')
        register_label_mapping(database, 'جمع دارایی‌ها', 'ASSETS_TOTAL',
                               evidence_reference='verified-source-section',
                               reviewed_by='analyst', status='verified')
        result = resolve_label(database, 'جمع دارایی ها')
        self.assertEqual(result['canonical_concept_id'], 'ASSETS_TOTAL')
        with database.connect_readonly() as conn:
            self.assertEqual(
                conn.execute('SELECT COUNT(*) FROM codal_financial_concept_map').fetchone()[0],
                1,
            )

    def test_financial_extractor_uses_central_database_gateway(self):
        calls = []
        original_connect = Database.connect

        def tracked_connect(database):
            calls.append(database.path)
            return original_connect(database)

        html = '<table><tr><th>شرح</th><th>مبلغ</th></tr><tr><td>جمع دارایی‌ها</td><td>1000</td></tr></table>'
        with patch.object(Database, "connect", tracked_connect):
            extract_and_persist(html, "doc-gateway-001", self.db, {"title": "صورت وضعیت مالی"})

        self.assertTrue(calls)
        self.assertTrue(all(path == self.db.resolve() for path in calls))

    def test_unmapped_label_stays_unmapped(self):
        result = resolve_label(self.db, 'جمع دارایی‌ها')
        self.assertEqual(result['mapping_status'], 'unmapped')
        self.assertIsNone(result['canonical_concept_id'])

    def test_candidate_mapping_is_not_applied(self):
        register_concept(self.db, 'ASSETS_TOTAL', canonical_name='Total assets',
                         statement_type='balance_sheet', definition='Total assets',
                         reference='User-approved accounting taxonomy reference')
        register_label_mapping(self.db, 'جمع دارایی‌ها', 'ASSETS_TOTAL',
                               evidence_reference='review-ticket-001',
                               reviewed_by='analyst', status='candidate')
        result = resolve_label(self.db, 'جمع دارایی ها')
        self.assertEqual(result['mapping_status'], 'candidate')
        self.assertIsNone(result['canonical_concept_id'])

    def test_verified_mapping_resolves_exact_normalized_label(self):
        register_concept(self.db, 'ASSETS_TOTAL', canonical_name='Total assets',
                         statement_type='balance_sheet', definition='Total assets',
                         reference='Accounting taxonomy ref')
        register_label_mapping(self.db, 'جمع دارایی‌ها', 'ASSETS_TOTAL',
                               evidence_reference='verified-source-section-2',
                               reviewed_by='analyst', status='verified')
        result = resolve_label(self.db, 'جمع دارایی ها')
        self.assertEqual(result['mapping_status'], 'verified')
        self.assertEqual(result['canonical_concept_id'], 'ASSETS_TOTAL')

    def test_conflicting_label_mapping_is_rejected(self):
        register_concept(self.db, 'ASSETS_TOTAL', canonical_name='Total assets',
                         statement_type='balance_sheet', definition='Total assets', reference='ref-a')
        register_concept(self.db, 'LIABILITIES_TOTAL', canonical_name='Total liabilities',
                         statement_type='balance_sheet', definition='Total liabilities', reference='ref-b')
        register_label_mapping(self.db, 'جمع', 'ASSETS_TOTAL', evidence_reference='ref-a', reviewed_by='analyst')
        with self.assertRaises(ValueError):
            register_label_mapping(self.db, 'جمع', 'LIABILITIES_TOTAL', evidence_reference='ref-b', reviewed_by='analyst')

    def test_extraction_persists_unmapped_status_and_later_applies_verified_mapping(self):
        html = '<table><tr><th>شرح</th><th>مبلغ</th></tr><tr><td>جمع دارایی‌ها</td><td>1000</td></tr></table>'
        extract_and_persist(html, 'doc-001', self.db, {'title': 'صورت وضعیت مالی'})
        with sqlite3.connect(self.db) as con:
            row = con.execute('SELECT item_label, canonical_concept_id, canonical_mapping_status FROM codal_extracted_statement_rows').fetchone()
        self.assertEqual(row[2], 'unmapped')
        register_concept(self.db, 'ASSETS_TOTAL', canonical_name='Total assets',
                         statement_type='balance_sheet', definition='Total assets', reference='taxonomy-ref')
        register_label_mapping(self.db, 'جمع دارایی‌ها', 'ASSETS_TOTAL',
                               evidence_reference='verified-source-section', reviewed_by='analyst', status='verified')
        changed = apply_existing_mappings(self.db)
        self.assertGreaterEqual(changed, 1)
        with sqlite3.connect(self.db) as con:
            row = con.execute('SELECT canonical_concept_id, canonical_mapping_status FROM codal_extracted_statement_rows').fetchone()
        self.assertEqual(row, ('ASSETS_TOTAL', 'verified'))


if __name__ == '__main__':
    unittest.main()
