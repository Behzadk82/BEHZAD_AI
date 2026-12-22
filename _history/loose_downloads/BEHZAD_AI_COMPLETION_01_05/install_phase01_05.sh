#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

TARGET="${1:-}"
if [ -z "$TARGET" ]; then
  if [ -f "$PWD/src/valuation/engine.py" ] && [ -d "$PWD/database" ]; then
    TARGET="$PWD"
  elif [ -d "$PWD/BEHZAD_AI" ]; then
    TARGET="$PWD/BEHZAD_AI"
  else
    echo "PROJECT_PATH_REQUIRED"
    exit 2
  fi
fi
TARGET="$(cd "$TARGET" && pwd)"
PKG_DIR="$(cd "$(dirname "$0")" && pwd)"
PATCH="$PKG_DIR/patch"

[ -f "$TARGET/src/valuation/engine.py" ] || { echo "VALUATION_ENGINE_NOT_FOUND"; exit 3; }
[ -d "$TARGET/database/backups" ] || mkdir -p "$TARGET/database/backups"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP="$TARGET/database/backups/pre_completion_01_05_$STAMP"
mkdir -p "$BACKUP"

cp -p "$TARGET/src/valuation/engine.py" "$BACKUP/engine.py"
HAD_TEST=0
if [ -f "$TARGET/tests/test_phase05_completion.py" ]; then
  HAD_TEST=1
  cp -p "$TARGET/tests/test_phase05_completion.py" "$BACKUP/test_phase05_completion.py"
fi

restore() {
  cp -p "$BACKUP/engine.py" "$TARGET/src/valuation/engine.py"
  if [ "$HAD_TEST" -eq 1 ]; then
    cp -p "$BACKUP/test_phase05_completion.py" "$TARGET/tests/test_phase05_completion.py"
  else
    rm -f "$TARGET/tests/test_phase05_completion.py"
  fi
}
trap 'status=$?; if [ "$status" -ne 0 ]; then restore; echo "INSTALL_FAILED_ORIGINAL_FILES_RESTORED"; fi' EXIT

cp -p "$PATCH/src/valuation/engine.py" "$TARGET/src/valuation/engine.py"
mkdir -p "$TARGET/tests"
cp -p "$PATCH/tests/test_phase05_completion.py" "$TARGET/tests/test_phase05_completion.py"

cd "$TARGET"
python -m compileall -q src/valuation/engine.py tests/test_phase05_completion.py
python -m pytest -q --ignore=database/backups

echo "PHASE_01_05_RELATIVE_VALUATION_PATCH: PASS"
echo "BACKUP: $BACKUP"
trap - EXIT
