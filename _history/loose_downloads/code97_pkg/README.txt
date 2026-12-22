BEHZAD_AI — CODE 97
Stage 02 / Batch 1: first five missing mother-reference mappings

Changes:
- Vortex Indicator -> VORTEX
- Linear Regression -> LINEAR_REGRESSION_INDICATOR
- Stochastic Oscillator -> STOCHASTIC
- Relative Vigor Index (RVI) -> RVI; accepts source input key `open` and legacy `open_`
- Chande Momentum Oscillator (CMO) -> CMO

The five mother reference IDs remain independent. Existing implementations are reused; no formulas are fabricated.

Install from the BEHZAD_AI project root:
  python code97_pkg/INSTALL_CODE97.py

The installer backs up modified files, installs two focused tests, compiles changed modules, runs focused tests and the full test suite, and restores original source files if validation fails.
No SQLite writes, schema changes, migrations, live network calls, or trading signals are introduced.
