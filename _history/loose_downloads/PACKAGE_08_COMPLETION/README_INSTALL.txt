BEHZAD_AI — PACKAGE 08 COMPLETION
=================================
This package completes the Stage 08 inventory/evidence workflow for all 211 catalogued components in 18 categories.

IMPORTANT:
- The existing Stage 08 package registered a catalog; it did not prove that all 211 components were installed.
- This package does NOT falsely mark cloud services, governance standards, IDEs, GPU drivers, or server runtimes as pip-installed.
- Termux profile attempts only a conservative core set. The 211-item inventory still records per-component verification as NOT_VERIFIED until evidence is collected.
- Linux CPU profile attempts all mapped Python distributions in a dedicated Linux environment. It may report failures for OS/native/dependency conflicts; inspect the JSON log.
- Linux GPU profile is separate and must only be used on a Linux host with matching NVIDIA drivers, CUDA and cuDNN.
- Cloud services require credentials/account setup; no secrets are included.

INSTALL IN TERMUX:
  cd ~/storage/downloads
  unzip -o BEHZAD_AI_PACKAGE_08_COMPLETION.zip -d PACKAGE_08_COMPLETION
  cd PACKAGE_08_COMPLETION
  python INSTALL_PACKAGE_08_COMPLETION.py --profile termux

OPTIONAL TERMUX CORE DEPENDENCY ATTEMPT:
  python INSTALL_PACKAGE_08_COMPLETION.py --profile termux --install

DEDICATED LINUX CPU ENVIRONMENT:
  python3 -m venv .venv-ai08
  . .venv-ai08/bin/activate
  python INSTALL_PACKAGE_08_COMPLETION.py --profile linux-cpu --install

GPU profile:
  Use only on a compatible Linux/NVIDIA host after the driver/CUDA/cuDNN stack is ready:
  python INSTALL_PACKAGE_08_COMPLETION.py --profile linux-gpu --install

The installer backs up the central SQLite database, performs no DB migration, merges only Stage 08-owned paths, preserves overwritten files with a timestamp suffix, runs project tests, and writes:
  PROJECT_CONTROL/PACKAGE_08_COMPLETION_REPORT.json

Stage 08 remains IN_PROGRESS until per-component import/smoke/integration evidence and separate source/infrastructure gates are satisfied.
