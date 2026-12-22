BEHZAD_AI — CODE 107
Stage 02 mother-reference metadata synchronization

Purpose:
Synchronize the existing 222 mother_indicator_references rows with the current
source registry mapping, because CODE106 found 181 database rows marked
implemented while the live source catalog maps 221 references.

Safety:
- Makes a verified SQLite backup before writing.
- Requires exact equality of the 222 source and database reference IDs.
- Updates only mother_indicator_references via the existing register_mother_catalog()
  function; does not add migrations, alter indicator_definitions, or alter the
  32-row mother_indicator_execution_registry.
- Preserves all mother reference IDs, including shared VWMA and VOLUME_DELTA keys.
- Leaves Iceberg Order Detection unimplemented: no real validated iceberg detector
  exists, and OHLCV data must not be used as a substitute for order-level evidence.
- On any failure after write begins, restores the database from the verified backup.
- Does not create trading signals.

Install from Termux:
  cd ~/storage/downloads || exit 1
  unzip -o BEHZAD_AI_STAGE02_BATCH10_CODE107.zip
  cd ~/storage/downloads/BEHZAD_AI || exit 1
  python ../code107_pkg/INSTALL_CODE107.py

The installer expects the project at ~/storage/downloads/BEHZAD_AI.
