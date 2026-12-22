CODE 108 FIX1 — fixes missing script entry point.
From Termux:
  cd ~/storage/downloads || exit 1
  unzip -o BEHZAD_AI_STAGE02_BATCH11_CODE108_FIX1.zip
  cd ~/storage/downloads/BEHZAD_AI || exit 1
  python ../code108_pkg/INSTALL_CODE108.py
  python scripts/stage02_test_evidence_audit_code108.py
This installs/replaces only the CODE108 audit script. It does not modify SQLite or migrations.
