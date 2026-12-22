#!/data/data/com.termux/files/usr/bin/bash
set -e

echo "[1/4] Updating packages..."
pkg update -y && pkg upgrade -y

echo "[2/4] Ensuring pip is up-to-date via pkg..."
pkg upgrade python-pip -y || pkg install python-pip -y

echo "[3/4] Installing Python libraries..."
pkg install -y python-numpy python-pandas matplotlib
pip install jupyterlab flask requests --break-system-packages

echo "[4/4] Done!"
echo "✅ BEHZAD_AI environment is ready!"
