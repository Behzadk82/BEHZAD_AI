#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BEHZAD_AI — Downloads Folder Analysis (READ-ONLY)
=================================================
- اسکن تمام مسیرهای محتمل دانلود
- هیچ فایلی تغییر نمی‌کند
- هیچ فایلی حذف نمی‌شود
- هیچ فایلی جابه‌جا نمی‌شود
"""
import os
import sys
import hashlib
from datetime import datetime
from collections import defaultdict

# مسیرهای محتمل دانلود
CANDIDATES = [
    os.path.expanduser("~/storage/downloads"),
    "/sdcard/Download",
    "/storage/emulated/0/Download",
    "/storage/emulated/0/Downloads",
    os.path.expanduser("~/downloads"),
    os.path.expanduser("~/Downloads"),
    os.path.expanduser("~/BEHZAD_AI/downloads"),
    os.path.expanduser("~/BEHZAD_AI/data/raw"),
    os.path.expanduser("~/BEHZAD_AI/data/cache"),
]

# دسته‌بندی پسوندها
EXT_CATEGORY = {
    # داده
    ".csv": "data", ".tsv": "data", ".xlsx": "data", ".xls": "data",
    ".parquet": "data", ".json": "data", ".xml": "data", ".db": "data",
    ".sqlite": "data", ".sqlite3": "data", ".feather": "data",
    # اسناد
    ".pdf": "document", ".doc": "document", ".docx": "document",
    ".txt": "document", ".md": "document", ".rtf": "document",
    # کد
    ".py": "code", ".js": "code", ".sh": "code", ".html": "code",
    ".css": "code", ".ipynb": "code",
    # آرشیو
    ".zip": "archive", ".tar": "archive", ".gz": "archive",
    ".rar": "archive", ".7z": "archive", ".bz2": "archive",
    # تصویر
    ".jpg": "image", ".jpeg": "image", ".png": "image", ".gif": "image",
    ".bmp": "image", ".webp": "image", ".svg": "image",
    # ویدیو
    ".mp4": "video", ".mkv": "video", ".avi": "video", ".mov": "video",
    # صدا
    ".mp3": "audio", ".wav": "audio", ".ogg": "audio",
    # بکاپ
    ".bak": "backup", ".old": "backup",
}


def human_size(n):
    for unit in ["B", "KB", "MB", "GB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def md5_of(path, limit=10 * 1024 * 1024):
    """md5 برای فایل‌های کوچک‌تر از 10MB (برای تشخیص تکراری)"""
    try:
        size = os.path.getsize(path)
        if size > limit:
            return None
        h = hashlib.md5()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None


def analyze_path(root):
    result = {
        "path": root,
        "exists": os.path.exists(root),
        "readable": False,
        "file_count": 0,
        "total_size": 0,
        "by_category": defaultdict(lambda: {"count": 0, "size": 0}),
        "by_ext": defaultdict(lambda: {"count": 0, "size": 0}),
        "by_month": defaultdict(int),
        "largest": [],
        "oldest": None,
        "newest": None,
        "duplicates": [],
        "errors": [],
        "files": [],
    }

    if not result["exists"]:
        return result

    if not os.access(root, os.R_OK):
        result["errors"].append(f"not readable: {root}")
        return result

    result["readable"] = True

    md5_map = defaultdict(list)

    for dirpath, dirnames, filenames in os.walk(root):
        # از پوشه‌های مخفی صرف نظر کن
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]

        for fn in filenames:
            if fn.startswith("."):
                continue
            fp = os.path.join(dirpath, fn)
            try:
                st = os.stat(fp)
            except Exception as e:
                result["errors"].append(f"stat failed {fp}: {e}")
                continue

            size = st.st_size
            mtime = st.st_mtime
            ext = os.path.splitext(fn)[1].lower()
            cat = EXT_CATEGORY.get(ext, "other")

            result["file_count"] += 1
            result["total_size"] += size

            result["by_category"][cat]["count"] += 1
            result["by_category"][cat]["size"] += size

            result["by_ext"][ext or "(no-ext)"]["count"] += 1
            result["by_ext"][ext or "(no-ext)"]["size"] += size

            try:
                ym = datetime.fromtimestamp(mtime).strftime("%Y-%m")
                result["by_month"][ym] += 1
            except Exception:
                pass

            result["files"].append({
                "path": fp,
                "size": size,
                "mtime": mtime,
                "ext": ext,
                "category": cat,
            })

            # بزرگ‌ترین فایل‌ها
            result["largest"].append((size, fp, mtime))

            # md5 برای تشخیص تکراری
            if size < 10 * 1024 * 1024 and size > 0:
                h = md5_of(fp)
                if h:
                    md5_map[h].append((fp, size))

    # مرتب‌سازی بزرگ‌ترین‌ها
    result["largest"].sort(reverse=True)
    result["largest"] = result["largest"][:15]

    # تکراری‌ها
    for h, files in md5_map.items():
        if len(files) > 1:
            result["duplicates"].append({
                "md5": h,
                "count": len(files),
                "size_each": files[0][1],
                "total_wasted": files[0][1] * (len(files) - 1),
                "files": [f[0] for f in files],
            })

    # قدیمی‌ترین و جدیدترین
    if result["files"]:
        oldest = min(result["files"], key=lambda x: x["mtime"])
        newest = max(result["files"], key=lambda x: x["mtime"])
        result["oldest"] = (oldest["path"], oldest["mtime"])
        result["newest"] = (newest["path"], newest["mtime"])

    # حذف فیلد files از خروجی نهایی (برای سبک ماندن)
    result["files"] = None

    return result


def fmt_ts(ts):
    try:
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(ts)


def print_report(results):
    print("\n" + "=" * 70)
    print("BEHZAD_AI — DOWNLOADS ANALYSIS REPORT (READ-ONLY)")
    print("=" * 70)
    print(f"Time: {datetime.now().isoformat(timespec='seconds')}")
    print()

    for r in results:
        print("─" * 70)
        print(f"📁 {r['path']}")
        print("─" * 70)

        if not r["exists"]:
            print("  ⛔ وجود ندارد / does not exist")
            print()
            continue

        if not r["readable"]:
            print("  ⛔ قابل خواندن نیست / not readable")
            print()
            continue

        print(f"  📊 تعداد فایل: {r['file_count']:,}")
        print(f"  💾 حجم کل: {human_size(r['total_size'])}")

        if r["file_count"] == 0:
            print("  ⚠️ پوشه خالی است")
            print()
            continue

        # دسته‌بندی
        print("\n  📂 دسته‌بندی:")
        for cat, info in sorted(r["by_category"].items(),
                                 key=lambda x: -x[1]["size"]):
            pct = 100 * info["size"] / r["total_size"] if r["total_size"] else 0
            print(f"    {cat:12s}  {info['count']:5d} فایل  "
                  f"{human_size(info['size']):>10s}  ({pct:5.1f}%)")

        # پسوندهای برتر
        print("\n  📎 ۱۰ پسوند پرتعداد:")
        top_ext = sorted(r["by_ext"].items(),
                         key=lambda x: -x[1]["count"])[:10]
        for ext, info in top_ext:
            print(f"    {ext:15s}  {info['count']:5d} فایل  "
                  f"{human_size(info['size']):>10s}")

        # بزرگ‌ترین‌ها
        print("\n  🏔 ۱۰ فایل بزرگ:")
        for size, fp, mtime in r["largest"][:10]:
            rel = fp.replace(r["path"] + "/", "")
            print(f"    {human_size(size):>10s}  {fmt_ts(mtime)}  {rel}")

        # بر اساس ماه
        print("\n  📅 توزیع بر اساس ماه:")
        for ym, n in sorted(r["by_month"].items())[-12:]:
            print(f"    {ym}  {'█' * min(n, 40)}  ({n})")

        # تکراری‌ها
        if r["duplicates"]:
            print(f"\n  🔁 فایل‌های تکراری: {len(r['duplicates'])} گروه")
            total_wasted = sum(d["total_wasted"] for d in r["duplicates"])
            print(f"     حجم هدررفته: {human_size(total_wasted)}")
            for d in r["duplicates"][:5]:
                print(f"     • {d['count']}× {human_size(d['size_each'])}  "
                      f"(md5={d['md5'][:12]}...)")
                for f in d["files"][:3]:
                    rel = f.replace(r["path"] + "/", "")
                    print(f"       - {rel}")

        # قدیمی/جدید
        if r["oldest"]:
            print(f"\n  🕰 قدیمی‌ترین: {fmt_ts(r['oldest'][1])}  "
                  f"→ {r['oldest'][0]}")
            print(f"  🆕 جدیدترین:  {fmt_ts(r['newest'][1])}  "
                  f"→ {r['newest'][0]}")

        # خطاها
        if r["errors"]:
            print(f"\n  ⚠️ خطاها: {len(r['errors'])}")
            for e in r["errors"][:5]:
                print(f"    - {e}")

        print()

    print("=" * 70)
    print("✅ ANÁLYSIS COMPLETE — NOTHING WAS MODIFIED")
    print("=" * 70)


def main():
    print(f"[analyze_downloads] checking {len(CANDIDATES)} candidate paths...")

    results = []
    for p in CANDIDATES:
        # مسیرهای یکسان را دوباره بررسی نکن
        real = os.path.realpath(p) if os.path.exists(p) else p
        if any(r["path"] == real for r in results):
            continue

        print(f"  → {p}")
        r = analyze_path(p)
        r["path"] = real
        results.append(r)

    print_report(results)

    # خلاصه نهایی
    print("\n📋 خلاصه مسیرهای موجود:")
    for r in results:
        if r["exists"]:
            print(f"  ✅ {r['path']}  "
                  f"({r['file_count']} فایل، {human_size(r['total_size'])})")
        else:
            print(f"  ⛔ {r['path']}  (وجود ندارد)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
