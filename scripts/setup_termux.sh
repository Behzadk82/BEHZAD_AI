#!/data/data/com.termux/files/usr/bin/bash
set -e

echo "[1/5] Updating packages..."
pkg update -y && pkg upgrade -y

echo "[2/5] Installing essential tools..."
pkg install -y python nodejs-lts git wget curl clang make vim nano openssh proot tar zip unzip htop neofetch ruby php golang perl build-essential

echo "[3/5] Setting up storage..."
termux-setup-storage || true

echo "[4/5] Installing Python tools..."
pip install --upgrade pip
pip install jupyterlab numpy pandas matplotlib requests flask fastapi

echo "[5/5] Installing Node.js tools..."
npm install -g yarn pm2

echo ""
echo "✅ BEHZAD_AI environment is ready!"
