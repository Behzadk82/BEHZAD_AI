CODE 102 — BEHZAD_AI Stage 02 Iran-market indicators batch 2

Run from the BEHZAD_AI project root:
  python ../code102_pkg/INSTALL_CODE102.py

Implements five separate mother references:
- Retail buy/sell volume ratio
- Retail money inflow (positive net buying value)
- Retail money outflow (positive net selling value)
- Retail net cash flow (signed buy value minus sell value)
- Small-trade turnover value (total turnover less identified block-trade value)

Inputs must be source-backed, timestamp-aligned market records in the same currency/unit.
Missing values remain null; zero denominators return null; invalid negative values and
block value exceeding total turnover are rejected. No synthetic data, trading signals,
database writes, or migrations are produced. Installer backs up modified source files,
runs focused and full pytest suites, and restores changed files on failure.
