"""Read-only Termux/Android deployment preflight; never opens the operational DB."""
from __future__ import annotations

import json
import platform
import shutil
import sys
from pathlib import Path


def run_preflight(project_root, *, minimum_python=(3, 11), required_free_bytes=250_000_000):
    if isinstance(required_free_bytes, bool) or not isinstance(required_free_bytes, int) or required_free_bytes < 0:
        raise ValueError("required_free_bytes must be a non-negative integer")
    root = Path(project_root).expanduser().resolve()
    checks = []
    def add(name, ok, detail):
        checks.append({"name": name, "status": "PASS" if ok else "BLOCKED", "detail": detail})

    py = sys.version_info[:2]
    add("python_version", py >= minimum_python, f"found={py[0]}.{py[1]} minimum={minimum_python[0]}.{minimum_python[1]}")
    machine = platform.machine().lower()
    is_android = hasattr(sys, "getandroidapilevel") or "ANDROID_ROOT" in __import__("os").environ
    add("architecture", machine in {"aarch64", "arm64"} or not is_android, f"machine={machine}; android={is_android}")
    add("project_root", root.exists() and root.is_dir(), str(root))
    if root.exists() and root.is_dir():
        usage = shutil.disk_usage(root)
        add("free_space", usage.free >= required_free_bytes, f"free_bytes={usage.free}; required={required_free_bytes}")
    else:
        add("free_space", False, "project root is unavailable")
    try:
        import sqlite3
        add("sqlite_runtime", bool(sqlite3.sqlite_version), f"sqlite_runtime={sqlite3.sqlite_version}; database_opened=NO")
    except Exception as exc:
        add("sqlite_runtime", False, type(exc).__name__)
    required_dirs = ("src", "tests", "tools", "PROJECT_CONTROL")
    for name in required_dirs:
        exists = (root / name).is_dir()
        add(f"directory:{name}", exists, "present" if exists else "missing")
    failed = [item["name"] for item in checks if item["status"] != "PASS"]
    return {
        "status": "READY" if not failed else "BLOCKED",
        "project_root": str(root),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "architecture": machine,
        "checks": checks,
        "blocking_checks": failed,
        "database_opened": False,
        "database_modified": False,
        "files_modified": False,
        "packages_installed": False,
        "deployment_performed": False,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--required-free-bytes", type=int, default=250_000_000)
    args = parser.parse_args()
    result = run_preflight(args.project_root, required_free_bytes=args.required_free_bytes)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["status"] == "READY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
