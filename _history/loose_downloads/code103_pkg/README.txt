CODE 103 — BEHZAD_AI Stage 02 Iran-market indicators batch 3

Run from the BEHZAD_AI project root:
  python ../code103_pkg/INSTALL_CODE103.py

Implements five separate mother references:
- Turnover value / market capitalization ratio (same currency unit required)
- Suspicious-volume threshold flag (default threshold 3.0; statistical flag, not a trading signal)
- Current volume / source-calculated monthly average volume
- Source-reported distinct active buyer-code count
- Source-reported distinct active seller-code count

Missing values remain null; zero denominators return null; invalid negative values,
non-integer counts, non-finite inputs, and invalid thresholds are rejected. The average
volume baseline and active-code counts must come from real, timestamp-aligned source data.
No synthetic data, database writes, migrations, or trading signals are produced.
The installer backs up modified files, runs focused and full pytest suites, and restores
changed files on failure.
