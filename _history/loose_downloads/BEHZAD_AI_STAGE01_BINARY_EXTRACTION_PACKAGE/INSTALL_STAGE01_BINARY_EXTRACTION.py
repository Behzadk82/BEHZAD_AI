#!/usr/bin/env python3
from __future__ import annotations
import os, shutil, subprocess, sys, time
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
FILES = [
    (PACKAGE / "src/core/codal_binary_extractor.py", Path("src/core/codal_binary_extractor.py")),
    (PACKAGE / "tests/test_stage01_binary_extraction.py", Path("tests/test_stage01_binary_extraction.py")),
]

def find_project():
    candidates = []
    if os.environ.get("BEHZAD_AI_PROJECT"):
        candidates.append(Path(os.environ["BEHZAD_AI_PROJECT"]).expanduser())
    candidates += [Path.home()/"storage/downloads/BEHZAD_AI",
                   Path("/storage/emulated/0/Download/BEHZAD_AI")]
    for p in candidates:
        if (p/"src/core").is_dir() and (p/"tests").is_dir() and (p/"database").is_dir():
            return p.resolve()
    raise SystemExit("BEHZAD_AI project not found. Set BEHZAD_AI_PROJECT to project root.")

def ensure_dependencies():
    modules = {"pypdf":"pypdf", "openpyxl":"openpyxl", "xlrd":"xlrd"}
    missing = []
    for module, package in modules.items():
        try: __import__(module)
        except ImportError: missing.append(package)
    if missing:
        print("INSTALLING_OPTIONAL_EXTRACTION_DEPENDENCIES:", ", ".join(missing), flush=True)
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", *missing], check=True)
        except subprocess.CalledProcessError:
            print("WARNING: pip could not install every optional parser; installation will continue.", flush=True)
    available = []
    unavailable = []
    for module in modules:
        try:
            __import__(module); available.append(module)
        except ImportError:
            unavailable.append(module)
    print("AVAILABLE_EXTRACTION_LIBRARIES:", ",".join(available) or "none", flush=True)
    print("MISSING_OPTIONAL_LIBRARIES:", ",".join(unavailable) or "none", flush=True)

def main():
    root = find_project()
    backup = root/"database/backups"/("pre_stage01_binary_extraction_"+time.strftime("%Y%m%dT%H%M%S"))
    backup.mkdir(parents=True, exist_ok=False)
    saved = []
    installed = []
    try:
        ensure_dependencies()
        for source, rel in FILES:
            if not source.is_file():
                raise RuntimeError(f"Package file missing: {source}")
            target = root/rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                dest = backup/rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, dest)
                saved.append((target, dest))
            else:
                installed.append(target)
            shutil.copy2(source, target)
        print("RUNNING_TARGETED_TESTS", flush=True)
        subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_stage01_binary_extraction.py"], cwd=root, check=True)
        print("RUNNING_FULL_TEST_SUITE", flush=True)
        subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=root, check=True)
        subprocess.run([sys.executable, "-m", "py_compile",
                        "src/core/codal_binary_extractor.py",
                        "tests/test_stage01_binary_extraction.py"], cwd=root, check=True)
        print("STAGE01_BINARY_EXTRACTION: PASS")
        print("PDF_TEXT_EXTRACTION: ENABLED (scanned pages are marked needs_ocr)")
        print("XLSX_EXTRACTION: ENABLED")
        print("XLS_EXTRACTION: ENABLED only when xlrd is available; otherwise dependency_missing")
        print("CENTRAL_DATABASE: unchanged; no migration applied")
        print("BACKUP:", backup)
        print("NOTE: OCR, semantic canonical mapping, unit inference and company identity inference are not performed.")
    except Exception as exc:
        for target in installed:
            try: target.unlink(missing_ok=True)
            except Exception: pass
        for target, source in reversed(saved):
            if source.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        print("STAGE01_BINARY_EXTRACTION: FAILED — FILES RESTORED")
        print("BACKUP:", backup)
        print("ERROR:", repr(exc))
        raise

if __name__ == "__main__":
    main()
