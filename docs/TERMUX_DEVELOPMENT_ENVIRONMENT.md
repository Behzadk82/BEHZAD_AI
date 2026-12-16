# BEHZAD_AI – Termux Development Environment

## One-command installation

Run from the cloned project root in Termux:

```bash
bash scripts/setup_termux.sh
```

The installer updates Termux, installs the requested system toolchain, requests Android shared-storage access, creates a project-local `.venv`, installs the Python development packages from `requirements-dev-termux.txt`, and installs the global Node.js tools `code-server`, `yarn`, and `pm2`.

## Included system packages

Python, Node.js LTS/npm, Git, wget, curl, Clang, Make, Vim, Nano, OpenSSH, proot, tar, zip/unzip, htop, neofetch, Termux:API package, Ruby, PHP, Go, Perl, and build-essential.

## Included Python packages

JupyterLab, NumPy, pandas, Matplotlib, Requests, Flask, FastAPI, and OpenAI Python SDK.

## Included Node.js tools

code-server, Yarn, and PM2.

## Start tools

```bash
source .venv/bin/activate
jupyter lab --ip=127.0.0.1
code-server --bind-addr 127.0.0.1:8080
pm2 status
```

Run JupyterLab or code-server in a separate Termux session when needed.

## Safety and project boundaries

- Python packages are installed in the project-local `.venv`; system Python is not modified by pip.
- The installer does not create, replace, migrate, or delete the SQLite database.
- Existing project files and database backups are preserved.
- Termux:API's Android companion application may need a separate installation from a trusted source; installing the Termux package alone does not install the Android app.
- Large native Python packages may take time to compile on Android. If a package fails, the installer stops and reports the failing command; it does not silently mark the environment ready.
- These tools are development dependencies. They do not constitute production deployment of PostgreSQL/TimescaleDB or any external market-data source.
