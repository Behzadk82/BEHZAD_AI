# STAGE 01 — Audit Checkpoint (Initial)

**Generated:** 2026-12-30T19:25:19+03:30
**Commit:** `b0335a2`
**Branch:** `main`

## Scope

Stage 01 = **Data Infrastructure** layer (per 19-stage master plan).

Focus per سند دوم §8:
- `src/data/service.py` — TSETMC/Codal/history/quality
- `src/core/market_data_contracts.py` & `market_data_service.py`
- `src/core/instrument_identity.py`
- `src/core/database.py`
- `database/schema/*.sql`

## 1. Data Layer File Inventory

| File | LOC | Size |
|---|---:|---:|
| `src/data/service.py` | 2850 | 122K |
| `src/data/providers.py` | 317 | 16K |
| `src/data/contracts.py` | 199 | 6.0K |
| `src/data/http.py` | 50 | 2.8K |
| `src/data/cli.py` | 39 | 3.0K |
| `src/core/database.py` | 179 | 8.2K |
| `src/core/market_data_contracts.py` | 344 | 14K |
| `src/core/market_data_service.py` | 172 | 8.0K |
| `src/core/instrument_identity.py` | 557 | 27K |
| `src/core/orchestrator.py` | 35 | 1.4K |
| `src/core/config.py` | 40 | 1.5K |
| `src/core/cli.py` | 50 | 2.2K |

## 2. Data Layer Tests

- Test files: **18**

### Results
```
/data/data/com.termux/files/usr/lib/python3.13/site-packages/pytest_asyncio/plugin.py:306: PytestDeprecationWarning: The configuration option "asyncio_default_fixture_loop_scope" is unset.
The event loop scope for asynchronous fixtures will default to the fixture scope. Future versions of pytest-asyncio will default the loop scope for asynchronous fixtures to "function" scope. Set the default fixture loop scope explicitly in order to avoid unexpected behavior in the future. Valid fixture loop scopes are: "function", "class", "module", "package", "session". Set it to "fixture-scope" to keep the current behavior.

  warnings.warn(PytestDeprecationWarning(_DEFAULT_FIXTURE_LOOP_SCOPE_UNSET))
.....................................................s.................. [ 51%]
....................................................................     [100%]
139 passed, 1 skipped in 159.82s (0:02:39)
```

## 3. Database Schema

- Schema SQL files: **34**
- DB tables: **113**
- Migration tables:
  - `schema_migrations`: 31 ردیف

## 4. Next Steps (sub-phases)

- [ ] **01-A** Deep audit `src/data/service.py` — responsibility breakdown
- [ ] **01-B** Verify DB path contract in `market_data_contracts.py`
- [ ] **01-C** `instrument_identity.py` — stable ID, alias history
- [ ] **01-D** Schema files vs DB tables — missing migrations
- [ ] **01-E** Duplicate persistence paths analysis
- [ ] **01-F** Mapping to 240-task references
- [ ] **01-G** Final report

## Status

**Stage 01 — IN PROGRESS** (initial inventory complete)


---

## 01-A — `src/data/service.py` Deep Audit

**Date:** 2026-12-30T19:48:20+03:30
**Commit:** `850e0e6`

- LOC: 2850  |  Size: 122K
- Data-layer tests: **91 passed**, 0 failed, 0 skipped
- Deep audit report: `PROJECT_CONTROL/AUDIT_CHECKPOINTS/STAGE01_01A_SERVICE_AUDIT.md`

- [x] 01-A Deep audit `src/data/service.py`
- [ ] 01-B Verify DB path contract
- [ ] 01-C `instrument_identity.py`
- [ ] 01-D Schema files vs DB tables
- [ ] 01-E Duplicate persistence paths
- [ ] 01-F Mapping to 240-task
- [ ] 01-G Final report
