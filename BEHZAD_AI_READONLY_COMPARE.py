import os, sys, json, hashlib, sqlite3, zipfile, subprocess
import ast, difflib, time
from pathlib import Path
from urllib.parse import quote

CURRENT = Path("/storage/emulated/0/Download/BEHZAD_AI")
OLD = Path("/storage/emulated/0/پروژه قدیمی")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI_FULL_MERGE_ANALYSIS.txt")

CANDIDATE_NAMES = [
    "BEHZAD_AI (۱)", "BEHZAD_AI_v0.4", "BEHZAD_AI_v0.1",
    "behzad_ai", "BEHZAD_AI_Render_Free_Mobile_v1",
    "BEHZAD_AI_COMPLETION_PACK", "BEHZAD_AI_REPAIR_BUNDLE",
    "PROJECT_1_stage1_database"
]

TEXT_EXT = {
    ".py", ".md", ".txt", ".json", ".yaml", ".yml", ".toml",
    ".ini", ".cfg", ".sql", ".sh", ".xml", ".html", ".css",
    ".js", ".ts", ".tsx", ".jsx", ".csv", ".env.example"
}

def run(cmd, cwd=None):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True,
                           text=True, timeout=60)
        return (p.stdout + p.stderr).strip()
    except Exception as e:
        return "ERROR: " + str(e)

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def safe_read(path, limit=2*1024*1024):
    try:
        if path.stat().st_size > limit:
            return None
        return path.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return None

def write_section(f, title):
    f.write("\n\n" + "="*90 + "\n")
    f.write(title + "\n")
    f.write("="*90 + "\n")

def project_files(root):
    result = {}
    for base, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if d not in {
            ".git", "__pycache__", ".mypy_cache"
        }]
        for name in files:
            p = Path(base) / name
            try:
                if p.is_symlink() or not p.is_file():
                    continue
                rel = p.relative_to(root).as_posix()
                result[rel] = p
            except Exception:
                pass
    return result

def db_report(f, path):
    f.write(f"\nDATABASE: {path}\n")
    try:
        uri = "file:" + quote(str(path), safe="/") + "?mode=ro"
        con = sqlite3.connect(uri, uri=True, timeout=10)
        con.execute("PRAGMA query_only=ON")
        f.write("INTEGRITY: " +
                str(con.execute("PRAGMA integrity_check").fetchone()) + "\n")
        f.write("FOREIGN_KEY_CHECK: " +
                str(con.execute("PRAGMA foreign_key_check").fetchmany(30)) + "\n")
        tables = con.execute(
            "SELECT name, sql FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        f.write(f"TABLE_COUNT: {len(tables)}\n")
        for table, sql in tables:
            f.write(f"\nTABLE: {table}\nSQL: {sql}\n")
            try:
                count = con.execute(
                    'SELECT COUNT(*) FROM "' + table.replace('"','""') + '"'
                ).fetchone()[0]
                f.write(f"ROW_COUNT: {count}\n")
                cols = con.execute(
                    'PRAGMA table_info("' + table.replace('"','""') + '")'
                ).fetchall()
                f.write("COLUMNS:\n")
                for c in cols:
                    f.write("  " + repr(c) + "\n")
                fks = con.execute(
                    'PRAGMA foreign_key_list("' +
                    table.replace('"','""') + '")'
                ).fetchall()
                f.write("FOREIGN_KEYS: " + repr(fks) + "\n")
            except Exception as e:
                f.write("TABLE_ERROR: " + str(e) + "\n")
        con.close()
    except Exception as e:
        f.write("DATABASE_READ_ERROR: " + repr(e) + "\n")

def python_report(f, path):
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=str(path))
        classes, functions = [], []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                classes.append((node.name, node.lineno))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append((node.name, node.lineno))
        f.write(f"\nPYTHON: {path}\n")
        f.write("SYNTAX: PASS\n")
        f.write("CLASSES: " + repr(sorted(classes)) + "\n")
        f.write("FUNCTIONS: " + repr(sorted(functions)) + "\n")
    except Exception as e:
        f.write(f"\nPYTHON: {path}\nSYNTAX: FAIL {e}\n")

def inspect_root(f, label, root):
    write_section(f, "PROJECT INSPECTION: " + label)
    f.write(f"PATH: {root}\n")
    if not root.is_dir():
        f.write("STATUS: NOT_FOUND\n")
        return {}
    files = project_files(root)
    f.write(f"FILE_COUNT: {len(files)}\n")
    total = 0
    hashes = {}
    for i, (rel, p) in enumerate(sorted(files.items()), 1):
        try:
            size = p.stat().st_size
            total += size
            digest = sha256(p)
            hashes[rel] = digest
            f.write(f"FILE|{rel}|{size}|{digest}\n")
            if p.suffix.lower() == ".py":
                python_report(f, p)
            if p.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
                db_report(f, p)
            if p.suffix.lower() == ".zip":
                f.write(f"\nZIP: {p}\n")
                try:
                    with zipfile.ZipFile(p) as z:
                        names = z.namelist()
                        f.write(f"ZIP_ENTRIES: {len(names)}\n")
                        for n in names:
                            f.write("ZIP_FILE: " + n + "\n")
                        bad = z.testzip()
                        f.write("ZIP_CRC: " + str(bad or "PASS") + "\n")
                except Exception as e:
                    f.write("ZIP_ERROR: " + repr(e) + "\n")
        except Exception as e:
            f.write(f"FILE_ERROR|{rel}|{repr(e)}\n")
        if i % 200 == 0:
            print(label, i, "/", len(files), flush=True)
    f.write(f"\nTOTAL_BYTES: {total}\n")
    git = root / ".git"
    if git.exists():
        f.write("\nGIT_STATUS:\n" + run(["git","status","--short","--branch"], root) + "\n")
        f.write("\nGIT_BRANCHES:\n" + run(["git","branch","-a"], root) + "\n")
        f.write("\nGIT_LOG:\n" + run(["git","log","-10","--oneline","--decorate"], root) + "\n")
        f.write("\nGIT_REMOTES:\n" + run(["git","remote","-v"], root) + "\n")
    else:
        f.write("\nGIT: .git directory not found\n")
    return hashes

def compare(f, current_label, current_root, current_hashes,
            old_label, old_root, old_hashes):
    write_section(f, f"COMPARISON: {current_label} VS {old_label}")
    c, o = set(current_hashes), set(old_hashes)
    common = sorted(c & o)
    only_c = sorted(c - o)
    only_o = sorted(o - c)
    changed = [x for x in common if current_hashes[x] != old_hashes[x]]
    same = [x for x in common if current_hashes[x] == old_hashes[x]]
    f.write(f"COMMON_FILES: {len(common)}\n")
    f.write(f"IDENTICAL_FILES: {len(same)}\n")
    f.write(f"CHANGED_FILES: {len(changed)}\n")
    f.write(f"CURRENT_ONLY: {len(only_c)}\n")
    f.write(f"OLD_ONLY: {len(only_o)}\n")
    for title, items in [
        ("CHANGED", changed), ("CURRENT_ONLY", only_c), ("OLD_ONLY", only_o)
    ]:
        f.write(f"\n--- {title} FILES ---\n")
        for x in items:
            f.write(x + "\n")
    f.write("\n--- LINE DIFFS FOR CHANGED TEXT FILES ---\n")
    for rel in changed:
        cp, op = current_root / rel, old_root / rel
        if cp.suffix.lower() not in TEXT_EXT:
            continue
        a, b = safe_read(cp), safe_read(op)
        if a is None or b is None:
            f.write(f"\nDIFF_SKIPPED_LARGE_OR_UNREADABLE: {rel}\n")
            continue
        f.write(f"\n### DIFF: {rel}\n")
        diff = list(difflib.unified_diff(
            b, a, fromfile=old_label+"/"+rel,
            tofile=current_label+"/"+rel, lineterm=""
        ))
        for line in diff[:2000]:
            f.write(line + "\n")
        if len(diff) > 2000:
            f.write("DIFF_TRUNCATED_AFTER_2000_LINES\n")

def main():
    if not CURRENT.is_dir() or not OLD.is_dir():
        print("ERROR: Project path not found.")
        sys.exit(2)

    candidates = []
    for name in CANDIDATE_NAMES:
        p = OLD / name
        if p.is_dir():
            candidates.append(p)

    # Avoid accidental duplicate roots.
    candidates = sorted(set(candidates), key=lambda p: str(p).lower())

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("BEHZAD_AI READ-ONLY FULL COMPARISON\n")
        f.write("DATE: " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
        f.write("CURRENT: " + str(CURRENT) + "\n")
        f.write("OLD_ROOT: " + str(OLD) + "\n")
        f.write("MODE: READ ONLY; NO MERGE; NO FILE MODIFICATION\n")
        f.write("CANDIDATES:\n")
        for p in candidates:
            f.write(str(p) + "\n")

        current_hashes = inspect_root(f, "CURRENT", CURRENT)

        old_hashes_by_root = {}
        for p in candidates:
            label = p.name
            old_hashes_by_root[str(p)] = inspect_root(f, label, p)
            compare(f, "CURRENT", CURRENT, current_hashes,
                    label, p, old_hashes_by_root[str(p)])

        write_section(f, "OLD ROOT DIRECTORY CLASSIFICATION")
        for p in sorted(OLD.iterdir()):
            if p.is_dir():
                count = sum(1 for _ in p.rglob("*") if _.is_file())
                f.write(f"DIRECTORY|{p.name}|FILES={count}\n")
            else:
                f.write(f"FILE|{p.name}\n")

        write_section(f, "PRELIMINARY MERGE RULES")
        f.write("1. Never overwrite current files automatically.\n")
        f.write("2. Preserve all original databases and backups.\n")
        f.write("3. Compare schemas before any database migration.\n")
        f.write("4. Select source-of-truth per module using tests and evidence.\n")
        f.write("5. Do not mark a feature complete from file presence alone.\n")
        f.write("6. Require integration tests and real-data validation.\n")

    print("\nREPORT CREATED:")
    print(OUT)
    print("SIZE:")
    print(OUT.stat().st_size, "bytes")

if __name__ == "__main__":
    main()
