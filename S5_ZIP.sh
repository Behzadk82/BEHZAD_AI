#!/data/data/com.termux/files/usr/bin/bash
cd /storage/emulated/0/Download/BEHZAD_AI

if ! command -v zip >/dev/null 2>&1; then
    echo "Installing zip..."
    pkg install -y zip 2>&1 | tail -2
fi

mkdir -p BEHZAD_AI_PACKAGES
STAMP=$(date +%Y%m%d_%H%M%S)
OUT="BEHZAD_AI_PACKAGES/BEHZAD_AI_FULL_${STAMP}.zip"

echo "Creating $OUT..."
zip -rq "$OUT" \
    src scripts docs PROJECT_CONTROL tests database/schema \
    main.py config.py requirements.txt README.md \
    -x '*.pyc' '*__pycache__*' '*.pkl' 2>/dev/null || true

if [ -f "$OUT" ]; then
    ls -lh "$OUT"
    sha256sum "$OUT" > "${OUT%.zip}.sha256"
    cat "${OUT%.zip}.sha256"
    echo ""
    echo "=== Top entries ==="
    unzip -l "$OUT" 2>/dev/null | tail -5
    echo ""
    echo "✅ ZIP created: $OUT"
else
    echo "zip failed — trying tar fallback..."
    tar -czf "${OUT%.zip}.tar.gz" src scripts docs PROJECT_CONTROL tests database/schema 2>/dev/null
    ls -lh "${OUT%.zip}.tar.gz"
    echo "✅ TAR created (fallback)"
fi
