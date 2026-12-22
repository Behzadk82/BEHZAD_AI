BEHZAD_AI — STAGE 01 / CODE 93
Codal PDF, XLSX and legacy XLS extraction package

INSTALL
1) Extract this ZIP in Downloads.
2) Run from Termux:
   cd ~/storage/downloads/BEHZAD_AI_STAGE01_BINARY_EXTRACTION_PACKAGE
   python INSTALL_STAGE01_BINARY_EXTRACTION.py

The installer detects the project at ~/storage/downloads/BEHZAD_AI or
/storage/emulated/0/Download/BEHZAD_AI. Alternatively set BEHZAD_AI_PROJECT.

It backs up replaced files, ensures pypdf/openpyxl/xlrd are installed, runs the
focused tests and then the complete project test suite. On any failure, the
changed project files are restored. No database migration or database rewrite
is performed.

LIMITS
- Text-based PDFs are extracted. Scanned/image-only pages are marked needs_ocr.
- XLSX formulas are preserved as formula text; they are not recalculated.
- XLS is supported through xlrd.
- No unit conversion, automatic financial concept mapping, symbol/name matching,
  or company identity inference is performed.
- This package implements extraction capability; it does not prove that Codal
  is reachable live or that live Codal documents have been ingested.
