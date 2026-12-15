# Stage 11 installation

Run from the BEHZAD_AI project root in Termux:

```bash
python PACKAGE_11_INDUSTRY_ANALYSIS/INSTALL_PACKAGE_11.py
```

The installer requires the existing central `database/behzad_ai.sqlite3`; it does not create a replacement database. It backs up the database and replaced files, installs the stage 11 module/service/migration/tests, applies additive migration `0020_industry_company_observations.sql`, runs tests, and checks database integrity. On failure it restores the prior files and SQLite backup.

Expected operational state after successful installation: `LIVE_SOURCE_ACCEPTANCE: AWAITING_SOURCE`, `STAGE_STATUS: IN_PROGRESS`.
