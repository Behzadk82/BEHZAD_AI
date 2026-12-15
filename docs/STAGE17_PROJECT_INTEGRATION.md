# Project integration review — Stage 17
- Uses the existing central SQLite gateway at `src/core/database.py`.
- Adds only an additive migration; installer backs up the database before copying files or applying migrations.
- Preserves the existing root layout and adds modules under the corresponding existing `src` domain.
- Unit tests validate contracts and failure cases; they do not substitute for real market-data acceptance.
- Required next evidence: Termux install report, DB health, migration ledger, real-source records, and end-to-end report.
