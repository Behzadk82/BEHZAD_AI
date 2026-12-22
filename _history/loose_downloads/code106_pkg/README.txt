BEHZAD_AI CODE 106 — STAGE 02 READ-ONLY RECONCILIATION AUDIT

Install from Termux:
  cd ~/storage/downloads
  unzip -o BEHZAD_AI_STAGE02_BATCH9_CODE106.zip
  cd ~/storage/downloads/BEHZAD_AI
  python ../code106_pkg/INSTALL_CODE106.py

Run:
  python scripts/stage02_reconciliation_audit_code106.py

The audit reads the central SQLite database and current project source. It writes JSON/TXT reports under reports/ but does not write to the database or add migrations. It compares the mother reference table, indicator definitions, execution registry, current callable source registry, and lexical test references. Lexical test hits are explicitly not treated as proof of independent tests. It does not create trading signals.
