BEHZAD_AI - STAGE 02 - 10 ACTION PACKAGE
CODE134-CODE143

INSTALL (Termux)
1) Copy this ZIP into ~/storage/downloads/BEHZAD_AI
2) From the project root run:

unzip -o BEHZAD_AI_STAGE02_BATCH10_CODE134.zip
cd ~/storage/downloads/BEHZAD_AI || exit 1
python -m py_compile code134_pkg/INSTALL_CODE134.py || exit 1
python code134_pkg/INSTALL_CODE134.py

PACKAGE SCOPE
- Repairs the Stage 02.10 Batch-5 alias mismatch.
- Registers source-backed orderflow functions in the unified indicator registry.
- Routes the 25 Iran-market indicator functions through mother_execution.calculate.
- Consolidates the duplicate ORDER_BOOK_IMBALANCE dispatch and calls its actual snapshot-based function.
- Runs registry, mother-catalog mapping, all 25 indicator dispatch, and real-snapshot acceptance checks.

SAFETY
- Creates a timestamped backup of each modified source file.
- Rolls back source files if any installation or acceptance check fails.
- Does not modify SQLite data or add migrations.
- Does not create market data, trading signals, or synthetic order-book inputs.
- CODE105 overlay is retained when its module exists; if absent, the registry falls back to the uploaded stage02_iran_batch5.py implementation.

OUTPUT
The installer prints PASS/FAIL, backup path, and JSON/text report paths.
