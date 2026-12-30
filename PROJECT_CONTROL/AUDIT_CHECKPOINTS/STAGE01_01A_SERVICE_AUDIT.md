# STAGE 01 — 01-A: Deep audit of src/data/service.py

**Generated:** 2026-12-30T19:50:35+03:30
**Commit:** `850e0e6`

## 1. File Metadata

- Path: `src/data/service.py`
- LOC: **2850**
- Size: **121 KB**
- Classes: **3**
- Top-level functions: **24**

## 2. Classes & Methods

| Class | LOC | Methods |
|---|---:|---:|
| `_CodalHTMLTextParser` | 24 | 5 |
| `_CodalLinkParser` | 26 | 2 |
| `DataService` | 1731 | 25 |

### Top 20 methods by LOC

| Method | LOC |
|---|---:|
| `DataService.database_quality_snapshot` | 269 |
| `DataService._persist_daily_history_records` | 223 |
| `DataService.collect_codal_search` | 168 |
| `DataService.quality_report` | 150 |
| `DataService.collect_symbol_history` | 139 |
| `DataService._persist_market_data_records` | 117 |
| `DataService._persist_codal_market_events` | 108 |
| `DataService._resolve_codal_document_identity` | 80 |
| `DataService.collect_market_watch` | 79 |
| `DataService._upsert_instrument` | 56 |
| `DataService._persist_participant_observation` | 46 |
| `DataService.get_daily_history` | 45 |
| `DataService._normalize_client_type_observation` | 45 |
| `DataService.backfill_codal_document_identities` | 41 |
| `DataService.audit_observation_contract` | 38 |
| `DataService.store_documents` | 29 |
| `_CodalLinkParser.handle_starttag` | 21 |
| `DataService._persist_market_watch_observation` | 14 |
| `DataService.register_default_sources` | 11 |
| `DataService.collect_rss_feed` | 10 |

### Top-level functions

- `extract_codal_financial_tables` (119 LOC)
- `fetch_codal_document_detail` (96 LOC)
- `fetch_and_store_codal_document_detail` (95 LOC)
- `extract_codal_financial_line_items` (75 LOC)
- `_extract_codal_values` (50 LOC)
- `validate_codal_financial_table_extraction` (50 LOC)
- `classify_codal_financial_statement` (48 LOC)
- `validate_codal_metadata` (47 LOC)
- `enrich_codal_financial_tables` (45 LOC)
- `validate_codal_line_items` (43 LOC)

## 3. Dependencies

### Third-party
- `providers`

### Internal (src.*)
- `src.core.codal_financial_extractor`
- `src.core.config`
- `src.core.database`
- `src.core.instrument_identity`
- `src.data.codal_attachments`
- `src.data.contracts`

### Stdlib (used)
- 14 modules: __future__, contextlib, datetime, hashlib, html, html, inspect, json, math, pathlib, re, typing, urllib, uuid

## 4. Database Access

- Direct `*.connect()` calls: **28**
- References to `Database` / `DatabaseGateway`: **2**

### SQL tables referenced (string literals)

| Table | Occurrences |
|---|---:|
| `instruments` | 14 |
| `data_quality_issues` | 7 |
| `company_documents` | 6 |
| `market_observations` | 5 |
| `market_data_batches` | 4 |
| `market_history_records` | 4 |
| `market_data_quality_issues` | 4 |
| `codal_extracted_statements` | 4 |
| `ingestion_runs` | 3 |
| `market_data_records` | 3 |
| `codal_extracted_statement_rows` | 3 |
| `a` | 2 |
| `data_sources` | 2 |
| `sqlite_master` | 2 |
| `codal_financial_concept_map` | 2 |
| `structure` | 1 |
| `raw` | 1 |
| `preserved` | 1 |
| `extraction` | 1 |
| `count` | 1 |
| `data_contract_audits` | 1 |
| `record` | 1 |
| `rows` | 1 |
| `row` | 1 |
| `cells` | 1 |
| `market_events` | 1 |
| `cell` | 1 |
| `market_history_ingestion_state` | 1 |
| `instrument_identity_registry` | 1 |
| `company_identity_registry` | 1 |

### Suspected duplicate-path tables (§8 الف سند دوم)

- ⚠️ `market_history_records`: **4** ارجاع
- ⚠️ `market_observations`: **5** ارجاع
- ⚠️ `market_data_records`: **3** ارجاع

**🚨 یافته مهم:** بیش از یک جدول از خانوادهٔ suspected استفاده می‌شود — مسیر ذخیره‌سازی موازی مشکوک است.

## 5. Test Coverage

- Test files: **13**
- Tests: **91 passed**, 0 failed, 0 skipped

### Tail of pytest
```
........................................................................ [ 79%]
...................                                                      [100%]
91 passed in 133.41s (0:02:13)
```

## 6. Findings & Next

- Deep audit of `src/data/service.py` completed.
- Sibling files to review in 01-B / 01-C:
  - `src/core/market_data_contracts.py`
  - `src/core/market_data_service.py`
  - `src/core/instrument_identity.py`

**Status: 01-A ✅ DONE**
