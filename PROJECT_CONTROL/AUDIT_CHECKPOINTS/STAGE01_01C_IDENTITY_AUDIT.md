# STAGE 01 — 01-C: instrument_identity

**Commit:** `ef6bc33`

- Path: `src/core/instrument_identity.py`
- LOC: **557**, Size: **26 KB**

### class `IdentityError` — 0 methods

### class `InstrumentIdentityService` — 11 methods
- `__init__`
- `_connect`
- `_initialize`
- `register_instrument`
- `register_company`
- `add_instrument_alias`
- `link_company`
- `resolve_instrument`
- `get_instrument`
- `get_company_links`
- `reconcile_from_instruments`

### SQL tables
- `instrument_identity_registry` — 7
- `instrument_identity_aliases` — 5
- `sqlite_master` — 3
- `instruments` — 3
- `company_identity_registry` — 2
- `instrument_company_links` — 2
- `existing` — 1
- `identity_resolution_audit` — 1
- `is` — 1

**Status: 01-C ✅ DONE**