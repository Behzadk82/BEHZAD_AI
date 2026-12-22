CODE 105 FIX1 — Stage 02 Iran-market indicators, final batch (items 21–25)

Run from the BEHZAD_AI project root:
  python ../code105_fix1_pkg/INSTALL_CODE105_FIX1.py

Five source-grounded calculations: free-float change; traded volume/free-float ratio;
dividend-adjusted total return; equal-weight constituent return; rolling symbol/index correlation.

The installer uses a unique module filename (stage02_iran_batch5_code105.py), never writes
stage02_iran_batch5.py, preserves pre-existing files, backs up changed files, runs focused and
full pytest suites, and rolls back its changes on failure. No database writes, migrations,
synthetic market data, or trading signals are generated. Missing/incomplete source data
propagate as null where applicable.
