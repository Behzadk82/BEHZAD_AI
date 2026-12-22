BEHZAD_AI - STAGE 08 - PACKAGE 03

Scope:
- AI08-02-009 NetworkX (data processing / graph utilities)
- AI08-08-001 Gymnasium (reinforcement-learning environment API)

Installation:
1. Extract this ZIP into /storage/emulated/0/Download/BEHZAD_AI
2. Run: bash install_stage08_package03.sh

Safety:
- Installs into .venv_stage08_termux, not global Python.
- Uses --only-binary=:all:; no native source compilation is attempted.
- Does not alter SQLite or project source files.
- Runs import and functional smoke tests.
- Updates only the two matching component records in PROJECT_CONTROL/STAGE08_LOCAL_INSTALL_STATUS.json.
- If no compatible binary wheels are available, installation stops rather than compiling from source.
