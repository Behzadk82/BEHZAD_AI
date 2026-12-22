#!/usr/bin/env python3
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DOWNLOADS = HERE.parent
PROJECT = DOWNLOADS / "BEHZAD_AI"
if not PROJECT.is_dir():
    raise SystemExit(f"BEHZAD_AI project folder not found: {PROJECT}")

sys.path.insert(0, str(HERE))
from stage02_catalog_sync_code107 import synchronize

try:
    result = synchronize(PROJECT)
except Exception as exc:
    print("CODE 107 FAILED — DATABASE RESTORE ATTEMPTED IF WRITE HAD STARTED")
    print(f"{type(exc).__name__}: {exc}")
    raise

print("CODE 107 INSTALL: PASS")
print(f"BACKUP: {result['backup']}")
print(f"MOTHER_REFERENCES: {result['mother_reference_summary']['reference_count']}")
print(f"STATUS_COUNTS: {result['mother_reference_summary']['status_counts']}")
print(f"UNIQUE_IMPLEMENTATION_KEYS: {result['mother_reference_summary']['unique_implementation_keys']}")
print(f"DUPLICATE_KEYS_PRESERVED: {result['mother_reference_summary']['duplicate_implementation_keys']}")
print(f"INDICATOR_DEFINITIONS_MODIFIED: {result['indicator_definitions_modified']}")
print(f"EXECUTION_REGISTRY_MODIFIED: {result['execution_registry_modified']}")
print(f"MIGRATION_ADDED: {result['migration_added']}")
print(f"DATABASE_INTEGRITY: {result['database_integrity']}")
print(f"FOREIGN_KEY_ERRORS: {result['foreign_key_errors']}")
print("TRADING_SIGNALS: NONE")
print(f"JSON_REPORT: {result['json_report']}")
print(f"TEXT_REPORT: {result['text_report']}")
