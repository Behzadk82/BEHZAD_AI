# Stage 04 — Fundamental Analysis Capability Catalog

| ID | Capability | Inputs | Output / control | Status |
|---|---|---|---|---|
| P04-01 | PDF statements | PDF + document metadata | Text extraction only; scanned/table layouts require OCR/layout validation | Awaiting source/dependency |
| P04-02 | XLSX statements | OOXML workbook | First worksheet row extraction | Implemented |
| P04-03 | Legacy XLS | XLS workbook | Optional xlrd adapter; explicit dependency status | Awaiting dependency |
| P04-04/05 | Canonical mapping | Raw account labels and values | Canonical concept + preserved unmapped rows | Implemented |
| P04-06/09 | Period, unit, currency, adjustment, timestamps | Statement context | Validated context or explicit error/partial status | Implemented |
| P04-10 | Metric lineage | Document IDs, row IDs, formula and inputs | Stable provenance envelope and hash | Framework implemented; real source linkage awaiting source |
| P04-11/15 | Ratios, EPS/DPS | Financial statement values | Margins, returns, liquidity, leverage, turnover, FCF, EPS, DPS | Implemented |
| P04-16/17 | Earnings quality and trends | Current and historical periods | Cash conversion, accrual proxy, FCF and multi-period evidence | Implemented |
| P04-18 | Peer comparison | Explicit peer records | Period/currency/frequency comparability gate | Logic implemented; real peer data awaiting source |
| P04-19/22 | Ownership, management, competitive position, industry | Source-linked company records | Completeness map; missing facts stay missing | Framework implemented; real records awaiting source |

## Explicit limitations
- No live Codal/TSETMC/peer/ownership/management/market-share records are fabricated.
- PDF extraction preserves embedded text where `pypdf` is installed; tabular parsing needs layout-specific validation. Scanned PDFs require OCR.
- XLSX extraction is dependency-free and reads the first worksheet. Legacy XLS requires `xlrd`.
- Every derived metric can carry document and row identifiers; lineage is marked unverified when those identifiers are absent.
- Peer comparisons are excluded when currency, period end, or frequency differs.
- No buy/sell signal, audit opinion, fraud conclusion, or investment recommendation is produced.
