PACKAGE_08_SOURCE_READINESS — Stage 08 automatic source readiness

Extract this ZIP into the existing BEHZAD_AI project root, then run:

cd /storage/emulated/0/Download/BEHZAD_AI/PACKAGE_08_SOURCE_READINESS
PY="/data/data/com.termux/files/home/.behzad_ai/venvs/stage08_package03/bin/python"
"$PY" INSTALL_PACKAGE_08_SOURCE_READINESS.py

The installer backs up the central SQLite database and replaced files, runs Stage 08 tests, profiles real market observations read-only, and writes a JSON report. It does not add migrations, create a second database, fabricate data, train a model, or mark Stage 08 complete.
