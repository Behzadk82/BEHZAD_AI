#!/usr/bin/env python3
# Read-only BEHZAD_AI audit. No files are changed, moved, renamed, or deleted.
import os, re, json, hashlib
from pathlib import Path
from datetime import datetime
from collections import defaultdict, Counter

ROOT = Path("/storage/emulated/0/Download/BEHZAD_AI").resolve()
OUT = Path.home() / "BEHZAD_AI_AUDIT"
OUT.mkdir(parents=True, exist_ok=True)
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
txt_path = OUT / f"BEHZAD_AI_AUDIT_{stamp}.txt"
json_path = OUT / f"BEHZAD_AI_AUDIT_{stamp}.json"

SKIP = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
        ".tox", ".venv", "venv", "node_modules"}
TEXT = {".txt", ".md", ".rst", ".py", ".sh", ".json", ".yaml", ".yml",
        ".toml", ".ini", ".cfg", ".sql", ".html", ".css", ".js", ".ts",
        ".xml", ".csv", ".log"}
ARCHIVES = {".zip", ".7z", ".rar", ".tar", ".gz", ".bz2", ".xz", ".whl"}
HINT = re.compile(r"(download|update|upgrade|patch|backup|old|copy|duplicate|final|new|latest|temp|tmp|test|sample|demo|export|import|package|release|artifact|github|commit|merge|restore|before|after)", re.I)
SECRET_NAMES = {".env", ".env.local", ".env.production", "id_rsa", "id_ed25519", "credentials.json", "secrets.json"}

def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024*1024), b""): h.update(b)
    return h.hexdigest()

def content(p):
    if p.name.lower() in SECRET_NAMES or p.name.lower().startswith(".env"):
        return "[OMITTED: sensitive configuration]"
    if p.stat().st_size > 2_000_000:
        return f"[OMITTED: large text file, {p.stat().st_size} bytes]"
    try: s = p.read_text(encoding="utf-8")
    except Exception: return "[OMITTED: not readable as UTF-8]"
    s = re.sub(r"(?i)(api[_-]?key|secret|token|password|passwd|authorization)\\s*[:=]\\s*['\\"]?[^'\\"\\s,;]+", r"\\1=[REDACTED]", s)
    s = re.sub(r"\\bgh[pousr]_[A-Za-z0-9_]{20,}\\b", "[REDACTED_GITHUB_TOKEN]", s)
    return s

if not ROOT.is_dir(): raise SystemExit(f"PROJECT ROOT NOT FOUND: {ROOT}")
dirs, files = [], []
for base, dn, fn in os.walk(ROOT):
    dn[:] = sorted(x for x in dn if x not in SKIP)
    bp = Path(base)
    for d in dn:
        p = bp/d
        dirs.append(str(p.relative_to(ROOT)))
    for name in fn:
        p = bp/name
        try:
            st = p.stat()
            rel = str(p.relative_to(ROOT))
            ext = p.suffix.lower()
            files.append({"path": rel, "size": st.st_size, "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                          "ext": ext, "sha256": digest(p), "root": p.parent == ROOT,
                          "text": ext in TEXT, "archive": ext in ARCHIVES, "name_hint": bool(HINT.search(name))})
        except Exception as e:
            files.append({"path": str(p), "error": str(e)})

hashes = defaultdict(list)
for x in files:
    if "sha256" in x: hashes[x["sha256"]].append(x["path"])
dupes = [{"sha256": h, "paths": ps} for h, ps in hashes.items() if len(ps)>1]
root_candidates = [x["path"] for x in files if x.get("root") and
                   (x["ext"] in {".txt", ".log", ".tmp", ".bak", ".old"} or
                    x.get("archive") or x.get("name_hint") or
                    (x["ext"] in {".md", ".rst"} and Path(x["path"]).stem.lower() not in
                     {"readme", "readme_fa", "license", "changelog", "contributing", "security"}) )]
suspects = [x for x in files if x.get("archive") or x.get("name_hint")]
texts = [{"path":x["path"], "content":content(ROOT/x["path"])} for x in sorted(files,key=lambda z:z["path"].lower())
         if x.get("text") and (ROOT/x["path"]).is_file()]
result = {"root":str(ROOT), "generated":datetime.now().isoformat(timespec="seconds"),
          "note":"READ ONLY: no project files changed. Credentials/env files omitted or redacted.",
          "directory_count":len(dirs), "file_count":len(files),
          "extensions":dict(Counter(x.get("ext","[none]") for x in files)),
          "directories":sorted(dirs), "files":files, "exact_duplicates":dupes,
          "root_cleanup_candidates":root_candidates, "download_update_archive_candidates":suspects,
          "text_file_contents_redacted":texts}
json_path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
with txt_path.open("w",encoding="utf-8") as f:
    def w(s=""): f.write(str(s)+"\\n")
    w("BEHZAD_AI — READ-ONLY COMPLETE INVENTORY"); w("="*72)
    w(f"ROOT: {ROOT}"); w(f"GENERATED: {result['generated']}")
    w(f"DIRECTORIES: {len(dirs)} | FILES: {len(files)}")
    w("\\n[1] EXTENSION COUNTS")
    for k,v in sorted(result["extensions"].items()): w(f"{k}: {v}")
    w("\\n[2] DIRECTORY TREE")
    for d in sorted(dirs): w(d+"/")
    w("\\n[3] ALL FILES: path | bytes | modified | sha256")
    for x in sorted(files,key=lambda z:z["path"].lower()):
        w(f"{x['path']} | {x.get('size')} | {x.get('mtime')} | {x.get('sha256',x.get('error'))}")
    w("\\n[4] EXACT DUPLICATES (identical SHA-256)")
    for d in dupes:
        w(d["sha256"])
        for p in d["paths"]: w("  "+p)
    if not dupes: w("None detected.")
    w("\\n[5] ROOT CLEANUP CANDIDATES — REVIEW ONLY")
    for p in root_candidates: w(p)
    w("\\n[6] DOWNLOAD / UPDATE / ARCHIVE CANDIDATES — REVIEW ONLY")
    for x in suspects: w(f"{x['path']} | {x.get('size')} bytes | {x.get('sha256')}")
    w("\\n[7] TEXT FILE CONTENTS (secrets redacted; files >2MB omitted)")
    for x in texts:
        w("\\n"+"="*72); w("FILE: "+x["path"]); w("-"*72); w(x["content"])
    w("\\nEND. THIS SCRIPT DOES NOT DELETE OR MOVE ANYTHING.")
print("AUDIT FINISHED — READ ONLY")
print("TXT:",txt_path)
print("JSON:",json_path)
print("FILES:",len(files),"DIRECTORIES:",len(dirs),"DUPLICATE GROUPS:",len(dupes))
