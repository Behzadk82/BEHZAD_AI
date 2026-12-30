#!/data/data/com.termux/files/usr/bin/bash
cd /storage/emulated/0/Download/BEHZAD_AI || exit 1
STAMP=$(date +%Y%m%d_%H%M%S)
BRANCH="agent/sync-$STAMP"
BACKUP="/storage/emulated/0/BEHZAD_AI_BACKUPS/sync_$STAMP"
mkdir -p "$BACKUP"
git status --porcelain > "$BACKUP/s.txt"
git log -1 --format=%H > "$BACKUP/h.txt"
cp -r PROJECT_CONTROL "$BACKUP/" 2>/dev/null
echo "BACKUP: $BACKUP"
echo "BRANCH: $BRANCH"
git fetch --no-tags origin 2>&1 | tail -2
git checkout -b "$BRANCH" 2>&1 | tail -1
git add src tests docs PROJECT_CONTROL scripts 2>/dev/null
git add config.py main.py requirements.txt README.md README_FA.md pytest.ini 2>/dev/null
git add market_data tools dashboard static 2>/dev/null
git add ROADMAP.md ROADMAP_V2.md PROJECT_STATE.md PROJECT_LOG.md CONTINUE_HERE.txt 2>/dev/null
BAD=$(git diff --cached --name-only | grep -E '\.(db|sqlite|sqlite3)(-wal|-shm)?$|\.env|\.key|\.pem' | head -5)
if [ -n "$BAD" ]; then
  echo "UNSTAGING:"
  echo "$BAD"
  echo "$BAD" | while read f; do git reset HEAD "$f" 2>/dev/null; done
fi
STAGED=$(git diff --cached --name-only | wc -l)
echo "STAGED: $STAGED"
if [ "$STAGED" -eq 0 ]; then
  echo "NO CHANGES - reverting branch"
  git checkout main 2>/dev/null
  git branch -D "$BRANCH" 2>/dev/null
  exit 0
fi
git commit -m "sync $STAMP" 2>&1 | tail -1
git push -u origin "$BRANCH" 2>&1 | tail -2
echo ""
echo "PR: https://github.com/Behzadk82/BEHZAD_AI/compare/main...$BRANCH"
echo "BACKUP: $BACKUP"
