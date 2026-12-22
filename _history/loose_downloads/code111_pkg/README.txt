CODE111 read-only inspection of mother reference 01.2.3.013 and matching registry keys.
Run from Termux:
  cd ~/storage/downloads || exit 1
  unzip -o BEHZAD_AI_STAGE02_BATCH14_CODE111.zip
  cd ~/storage/downloads/BEHZAD_AI || exit 1
  python ../code111_pkg/INSTALL_CODE111.py
  python scripts/stage02_standard_deviation_inspection_code111.py
No database writes or migrations.
