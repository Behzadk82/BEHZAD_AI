BEHZAD_AI — Stage 01 / TSETMC market-watch normalization

Termux installation (run exactly):
cd ~/storage/downloads || exit 1
unzip -o BEHZAD_AI_STAGE01_TSETMC_NORMALIZATION.zip -d .
python BEHZAD_AI_STAGE01_PATCH/INSTALL_STAGE01_TSETMC_FIX.py

This package addresses the TSETMC market-watch response envelope and stable instrument identity aliases.
It adds response-shape metadata to the collection result and four focused parser tests.
The installer backs up the two existing source files before replacement and restores them if tests fail.

IMPORTANT: This is the first corrective package for the Stage 01 findings, not completion of all 13 Stage 01 findings or all 191 project findings. It does not claim live TSETMC connectivity, resolve geo/IP restrictions, or complete Codal PDF/XLS extraction. Live connectivity must be confirmed by running the existing collection workflow after installation. No market data or missing identity is fabricated.
