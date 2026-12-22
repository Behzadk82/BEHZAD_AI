CODE 101 — BEHZAD_AI Stage 02 Iran-market indicators batch 1

From the BEHZAD_AI project root:
  python ../code101_pkg/INSTALL_CODE101.py

Adds five source-dependent Iranian-market calculations:
- Retail/institutional average buying power ratio
- Retail/institutional average selling power ratio
- Retail average buy value per buyer
- Retail average sell value per seller
- Buyer/seller count ratio

Inputs must come from real, timestamp-aligned market records. Missing values remain null;
zero denominators return null. Counts must be nonnegative whole numbers. No signals are emitted.
The installer backs up changed files, runs focused and full pytest suites, and rolls back on failure.
No database writes or migrations are performed.
