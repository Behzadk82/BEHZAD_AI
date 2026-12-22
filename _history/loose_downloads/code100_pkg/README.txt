BEHZAD_AI CODE 100 - STAGE 02 BATCH 3

Integrates five existing indicator modules into the unified registry and maps
five exact mother-catalog references:
- Negative Volume Index (NVI)
- Positive Volume Index (PVI)
- Volume Rate of Change (VOLUME_ROC)
- Support and Resistance Zones (SUPPORT_RESISTANCE_ZONES)
- Market Structure High/Low (MARKET_STRUCTURE)

Run from the BEHZAD_AI project root:
  python code100_pkg/INSTALL_CODE100.py

The installer backs up the registry and mother catalog, installs a focused
test, compiles changed modules, runs focused and full pytest suites, and rolls
back changed files if validation fails. It does not modify the central SQLite
database, add migrations, create synthetic data, or generate trading signals.
