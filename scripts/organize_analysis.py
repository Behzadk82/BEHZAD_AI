#!/usr/bin/env python3
# READ-ONLY structure analysis
import os
from collections import defaultdict

DIRS = [
    ("TOOLBOX", "/data/data/com.termux/files/home/BEHZAD_AI"),
    ("MAIN", "/data/data/com.termux/files/home/storage/downloads/BEHZAD_AI"),
    ("SAFETY", "/data/data/com.termux/files/home/STORAGE_SAFETY"),
]

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules"}


def human_size(n):
    for u in ["B", "KB", "MB", "GB"]:
        if n < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"


def walk_top(root, max_depth=2):
    """file tree up to max_depth, with sizes"""
    result = {"dirs": [], "files": []}

    def _walk(path, depth, prefix=""):
        if depth > max_depth:
            return
        try:
            entries = sorted(os.listdir(path))
        except Exception:
            return

        dirs = [e for e in entries if os.path.isdir(os.path.join(path, e)) and e not in SKIP_DIRS]
        files = [e for e in entries if os.path.isfile(os.path.join(path, e))]

        for d in dirs:
            full = os.path.join(path, d)
            try:
                size = sum(
                    os.path.getsize(os.path.join(dp, f))
                    for dp, _, fs in os.walk(full) for f in fs
                )
                count = sum(len(fs) for _, _, fs in os.walk(full))
            except Exception:
                size, count = 0, 0

            indent = "  " * depth
            result["dirs"].append({
                "path": full,
                "depth": depth,
                "size": size,
                "count": count,
                "name": d,
            })
            if depth < max_depth:
                _walk(full, depth + 1)

        for f in files:
            full = os.path.join(path, f)
            try:
                size = os.path.getsize(full)
            except Exception:
                size = 0
            result["files"].append({
                "path": full,
                "size": size,
                "name": f,
                "depth": depth,
            })

    _walk(root, 0)
    return result


def print_tree(root, label):
    if not os.path.exists(root):
        print(f"  ⛔ {root} — وجود ندارد")
        return

    print(f"  📁 {root}")
    data = walk_top(root, max_depth=2)

    # root-level files first
    root_files = [f for f in data["files"] if f["depth"] == 0]
    for f in sorted(root_files, key=lambda x: -x["size"]):
        print(f"    📄 {f['name']:45s} {human_size(f['size']):>10s}")

    # dirs sorted by size
    for d in sorted(data["dirs"], key=lambda x: -x["size"]):
        if d["depth"] > 2:
            continue
        indent = "  " * (d["depth"] + 2)
        marker = "📁"
        print(f"{indent}{marker} {d['name'] + '/':45s} {human_size(d['size']):>10s}  ({d['count']} فایل)")


def main():
    print("=" * 80)
    print("BEHZAD_AI — STRUCTURE ANALYSIS (READ-ONLY)")
    print("=" * 80)

    for label, root in DIRS:
        print("")
        print("=" * 80)
        print(f"📍 {label}")
        print("=" * 80)
        print_tree(root, label)


if __name__ == "__main__":
    main()
