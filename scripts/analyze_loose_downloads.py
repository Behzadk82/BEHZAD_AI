#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
READ-ONLY analysis of LOOSE files in Downloads root.
Excludes BEHZAD_AI/ (organized project).

Checks:
  1. List all loose files (not in subdirs)
  2. Size breakdown by category
  3. Reference check against project
  4. Recommendation: keep or delete
"""
import os
from collections import defaultdict

DOWNLOADS = "/storage/emulated/0/Download"
PROJECT = "/storage/emulated/0/Download/BEHZAD_AI"


def human(n):
    for u in ["B", "KB", "MB", "GB", "TB"]:
        if abs(n) < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PB"


# 1) List loose files
loose = []
other_dirs = []
for e in sorted(os.listdir(DOWNLOADS)):
    p = os.path.join(DOWNLOADS, e)
    if os.path.isfile(p):
        loose.append({
            "name": e, "path": p, "size": os.path.getsize(p),
            "ext": os.path.splitext(e)[1].lower() or "(no-ext)"
        })
    elif os.path.isdir(p) and e != "BEHZAD_AI":
        size = count = 0
        for dp, _, fs in os.walk(p):
            for f in fs:
                try:
                    size += os.path.getsize(os.path.join(dp, f))
                    count += 1
                except Exception:
                    pass
        other_dirs.append({"name": e, "size": size, "count": count})


print("=" * 80)
print("LOOSE FILES IN DOWNLOADS ROOT — ANALYSIS (READ-ONLY)")
print("=" * 80)
print()
print(f"Loose files:  {len(loose)}")
print(f"Total size:   {human(sum(f['size'] for f in loose))}")
print()
print(f"Other subdirs (not BEHZAD_AI): {len(other_dirs)}")
for d in sorted(other_dirs, key=lambda x: -x["size"])[:15]:
    print(f"  {human(d['size']):>10s}  {d['count']:5d} files  {d['name']}/")

# 2) By extension
by_ext = defaultdict(lambda: {"count": 0, "size": 0})
for f in loose:
    by_ext[f["ext"]]["count"] += 1
    by_ext[f["ext"]]["size"] += f["size"]

print()
print("=" * 80)
print("BY EXTENSION (loose files)")
print("=" * 80)
for ext, info in sorted(by_ext.items(), key=lambda x: -x[1]["size"]):
    print(f"  {ext:15s}  {info['count']:5d} files  {human(info['size']):>10s}")

# 3) Reference check
print()
print("=" * 80)
print("REFERENCE CHECK vs PROJECT")
print("=" * 80)
print("(searching for filename mentions in project code/docs)")
print()

targets = {f["name"] for f in loose}
hits = defaultdict(list)

scan_exts = (".py", ".md", ".txt", ".json", ".sh",
             ".yml", ".yaml", ".ini", ".cfg")

for dp, dns, fns in os.walk(PROJECT):
    dns[:] = [d for d in dns if d not in ("__pycache__", ".git")]
    for fn in fns:
        if not fn.endswith(scan_exts):
            continue
        fp = os.path.join(dp, fn)
        try:
            with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
                content = fh.read()
        except Exception:
            continue
        for t in targets:
            if t in content:
                hits[t].append(fp)

# 4) Summary
safe_files, safe_size = [], 0
ref_files, ref_size = [], 0

for f in loose:
    if f["name"] in hits:
        ref_files.append(f)
        ref_size += f["size"]
    else:
        safe_files.append(f)
        safe_size += f["size"]

print(f"🟢 NOT referenced (safe to delete):  {len(safe_files)} files, {human(safe_size)}")
print(f"🔴 Referenced (investigate):          {len(ref_files)} files, {human(ref_size)}")
print()

# 5) Top 30 largest loose files
print("=" * 80)
print("TOP 30 LARGEST LOOSE FILES")
print("=" * 80)
for f in sorted(loose, key=lambda x: -x["size"])[:30]:
    ref = f"REF×{len(hits[f['name']])}" if f["name"] in hits else "safe"
    print(f"  {human(f['size']):>10s}  {ref:>8s}  {f['name']}")

# 6) Referenced files (for review)
if ref_files:
    print()
    print("=" * 80)
    print("REFERENCED LOOSE FILES (review before delete)")
    print("=" * 80)
    for f in sorted(ref_files, key=lambda x: -x["size"]):
        print(f"  {human(f['size']):>10s}  {f['name']}")
        for r in hits[f["name"]][:3]:
            print(f"             → {r}")
        if len(hits[f["name"]]) > 3:
            print(f"             → ... and {len(hits[f['name']])-3} more")

print()
print("=" * 80)
print("READ-ONLY — NOTHING MODIFIED")
print("=" * 80)
