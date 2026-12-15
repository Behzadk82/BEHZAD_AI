BEHZAD_AI — PACKAGE 08 AI/ML ECOSYSTEM

Run from the BEHZAD_AI project root after copying/extracting this package.
The installer preserves the central SQLite DB and creates a pre-install backup.
No database migration is needed; the existing quant_ai_sentiment_artifacts table is reused.
The package catalogs all user-listed components. It does not force-install incompatible frameworks on Android/Termux.
Use requirements/ profiles only on matching Linux/server/GPU environments after checking vendor compatibility.

Termux:
  unzip -o PACKAGE_08_AI_ML_ECOSYSTEM.zip -d .
  python INSTALL_PACKAGE_08.py
