BEHZAD_AI — CODE 98 — STAGE 02 BATCH 1

Implements the first five missing indicator references:
1) Vortex Indicator
2) Linear Regression Indicator
3) Stochastic Oscillator
4) Relative Vigor Index (RVI)
5) Chande Momentum Oscillator (CMO)

Install from the BEHZAD_AI project root:
  python code98_pkg/INSTALL_CODE98.py

The installer backs up modified files under database/backups/pre_code98_*/,
installs an additive indicator module, updates the central indicator registry
and mother-reference aliases, runs focused tests and the complete pytest suite,
and restores modified files if any check fails.

No database file is modified. No migration is added. No mock market data is
inserted. No trading signals are generated. Outputs preserve input series length
and use null during warm-up or where inputs are incomplete.
