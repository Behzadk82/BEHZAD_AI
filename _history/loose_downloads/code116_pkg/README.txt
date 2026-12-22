CODE116 — self-contained repair for CODE114 audit installer.
The package includes the CODE114 audit script, so no earlier package directory is required.
Run:
cd ~/storage/downloads
unzip -o BEHZAD_AI_STAGE02_BATCH19_CODE116.zip
cd ~/storage/downloads/BEHZAD_AI
python ../code116_pkg/INSTALL_CODE116.py
python scripts/stage02_registry_forensics_code114.py
No database writes or migrations.
