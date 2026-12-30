#!/usr/bin/env python3
"""READ-ONLY preflight for organizing MAIN."""
import os
import re

MAIN = "/data/data/com.termux/files/home/storage/downloads/BEHZAD_AI"

# Files/folders that might be imported by code
PACKAGES = [
    "PACKAGE_", "INSTALL_", "behzad_phase", "db03", "db04",
    "BEHZAD_AI_DB02", "BEHZAD_AI_DB03", "BEHZAD_AI_DB03A",
    "BEHZAD_AI_DB03B", "BEHZAD_AI_DB03C", "BEHZAD_AI_DB03D",
    "DB01_BASELINE", "code134_pkg", "code144_pkg",
    "collect_project_data", "check_stage08_installed", "BEHZAD_FULL_AUDIT",
]

# Code roots where imports live
CODE_ROOTS = ["src", "tests", "scripts", "frontend", "server"]

def scan_imports():
    """Find references to stage scripts/packages from active code."""
    hits = []
    pattern = re.compile(
        r'(?:import|from)\s+(' + '|'.join(p.replace('_', r'[\w_]*') for p in PACKAGES) + r')',
        re.IGNORECASE
    )

    for root in CODE_ROOTS:
        root_path = os.path.join(MAIN, root)
        if not os.path.isdir(root_path):
            continue
        for dirpath, _, files in os.walk(root_path):
            for f in files:
                if not f.endswith((".py", ".pyx")):
                    continue
                fp = os.path.join(dirpath, f)
                try:
                    with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
                        content = fh.read()
                    for m in pattern.finditer(content):
                        hits.append({
                            "file": fp,
                            "line": content[:m.start()].count("\n") + 1,
                            "match": m.group(0),
                        })
                except Exception:
                    pass
    return hits


def check_folder_exists(name):
    return os.path.exists(os.path.join(MAIN, name))


print("=" * 70)
print("PREFLIGHT — SAFE TO ORGANIZE?")
print("=" * 70)
print("MAIN:", MAIN)
print("")

# 1) Check which package folders exist
print("─── Historical packages found ───")
for p in PACKAGES:
    found = []
    for entry in os.listdir(MAIN):
        if entry.startswith(p):
            found.append(entry)
    if found:
        print(f"  {p:25s}: {len(found)} items")
print("")

# 2) Check code for imports of these packages
print("─── Code referencing historical packages ───")
hits = scan_imports()
if not hits:
    print("  ✅ No imports found — safe to move all historical packages")
else:
    print(f"  ⚠️  {len(hits)} imports found:")
    for h in hits[:20]:
        print(f"    {h['file']}")
        print(f"      line {h['line']}: {h['match']}")
print("")

print("=" * 70)
print("READ-ONLY COMPLETE")
print("=" * 70)
