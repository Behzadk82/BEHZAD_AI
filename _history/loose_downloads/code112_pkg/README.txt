CODE 112 — Stage 02 ROLLING_STD source audit

Run from the BEHZAD_AI project root in Termux:

python ../code112_pkg/INSTALL_CODE112.py
python scripts/stage02_rolling_std_source_audit_code112.py

Read-only inspection. It prints the actual implementation source and finds test
files mentioning ROLLING_STD. A textual test match is not proof of numerical
correctness. No database changes or migrations are performed.
