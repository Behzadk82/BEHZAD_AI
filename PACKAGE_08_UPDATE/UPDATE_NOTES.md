# PACKAGE_08_UPDATE — Release Notes

- Refreshed from the uploaded `BEHZAD_AI_SOURCE.tar.gz`.
- Retains the 211 component inventory, 18 categories, and roadmap references 74–95.
- Retains platform separation for Termux ARM64, Linux CPU, Linux GPU, and Cloud.
- Removes `__pycache__` and Python bytecode from the install payload.
- Installer adds a grouped inventory snapshot from the existing central `market_observations` table to the integration report.
- The package does not create a second database or add migrations.
- The existing live Stage 08 component ledger is preserved during installation.
- Stage 08 remains `IN_PROGRESS` until real-source training/evaluation and server API/frontend acceptance are complete.
