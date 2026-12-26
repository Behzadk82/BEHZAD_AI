#!/usr/bin/env python3
"""BEHZAD_AI Termux Bridge v1 - restricted, read-only command queue.
GitHub issue #39 command format:
BEHZAD_BRIDGE {"id":"unique-id","op":"status"}
Allowed operations: status, git_snapshot, python_env.
Only the repository owner may submit commands. No arbitrary shell execution.
"""
from __future__ import annotations
import argparse, json, os, platform, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path
OWNER = "Behzadk82"
REPO = "BEHZAD_AI"
ISSUE = 39
API = "https://api.github.com"
PREFIX = "BEHZAD_BRIDGE "
STATE = Path.home() / ".behzad_ai_bridge_state.json"
POLL_SECONDS = 15
MAX_COMMENT = 8000

def stop(message: str, code: int = 2) -> None:
    print("BRIDGE_ERROR=" + message, file=sys.stderr)
    raise SystemExit(code)

def gh_token() -> str:
    try:
        p = subprocess.run(["gh", "auth", "token"], check=True, capture_output=True, text=True)
        token = p.stdout.strip()
        if not token: stop("GITHUB_TOKEN_EMPTY")
        return token
    except FileNotFoundError: stop("GH_CLI_NOT_INSTALLED")
    except subprocess.CalledProcessError: stop("GH_AUTH_REQUIRED")

def api(token: str, path: str, method: str = "GET", payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Accept": "application/vnd.github+json", "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json",
        "User-Agent": "BEHZAD_AI-Termux-Bridge/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            raw = response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        detail = e.read(1000).decode("utf-8", "replace")
        raise RuntimeError(f"GITHUB_HTTP_{e.code}: {detail}") from e
    except Exception as e:
        raise RuntimeError(f"GITHUB_API_ERROR: {type(e).__name__}: {e}") from e

def load_state():
    if not STATE.exists(): return {"last_comment_id": 0, "processed": []}
    try:
        obj = json.loads(STATE.read_text(encoding="utf-8"))
        if not isinstance(obj, dict): raise ValueError("state is not an object")
        obj.setdefault("last_comment_id", 0); obj.setdefault("processed", [])
        return obj
    except Exception: stop("STATE_FILE_INVALID; preserve it and inspect manually")

def save_state(state):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(tmp, 0o600); tmp.replace(STATE)

def find_repo(start: Path) -> Path:
    p = start.resolve()
    for candidate in (p, *p.parents):
        if (candidate / ".git").exists(): return candidate
    stop("PROJECT_GIT_REPOSITORY_NOT_FOUND")

def git(repo: Path, *args: str) -> str:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=20)
    if p.returncode: return "ERROR: " + (p.stderr.strip() or f"git exit {p.returncode}")
    return p.stdout.strip()

def snapshot(repo: Path):
    branch = git(repo, "branch", "--show-current")
    head = git(repo, "rev-parse", "HEAD")
    upstream = git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    status = git(repo, "status", "--porcelain=v1")
    lines = [x for x in status.splitlines() if x.strip()]
    tracked = sum(1 for x in lines if x[0:2] != "??")
    untracked = sum(1 for x in lines if x[0:2] == "??")
    return {"project": str(repo), "branch": branch, "head": head, "upstream": upstream,
            "worktree_entries": len(lines), "tracked_changes": tracked, "untracked_paths": untracked,
            "git_status_mode": "read-only"}

def execute(repo: Path, command: dict):
    op = command.get("op")
    if op == "status":
        return {"op": op, "cwd": str(Path.cwd()), "project": str(repo),
                "device": platform.node(), "system": platform.platform(),
                "python": sys.version.split()[0], "git": snapshot(repo),
                "database_access": "NOT_PERFORMED"}
    if op == "git_snapshot":
        return {"op": op, "git": snapshot(repo), "database_access": "NOT_PERFORMED"}
    if op == "python_env":
        return {"op": op, "python": sys.version, "executable": sys.executable,
                "platform": platform.platform(), "cwd": str(Path.cwd()),
                "database_access": "NOT_PERFORMED"}
    return {"error": "OPERATION_NOT_ALLOWED", "allowed": ["status", "git_snapshot", "python_env"]}

def post_result(token: str, request_id: str, result: dict):
    body = "BEHZAD_BRIDGE_RESULT " + request_id + "\n"
    body += json.dumps(result, ensure_ascii=False, indent=2)[:MAX_COMMENT]
    api(token, f"/repos/{OWNER}/{REPO}/issues/{ISSUE}/comments", "POST", {"body": body})

def parse_command(body: str):
    for line in body.splitlines():
        line = line.strip()
        if line.startswith(PREFIX):
            try:
                value = json.loads(line[len(PREFIX):])
                if isinstance(value, dict) and isinstance(value.get("id"), str): return value
            except json.JSONDecodeError: return None
    return None

def run(repo: Path, once: bool):
    token = gh_token()
    state = load_state()
    print(f"BRIDGE=READY ISSUE={ISSUE} PROJECT={repo}")
    print("ALLOWED=status,git_snapshot,python_env")
    print("DATABASE_ACCESS=DISABLED")
    print("ARBITRARY_SHELL=DISABLED")
    while True:
        try:
            comments = api(token, f"/repos/{OWNER}/{REPO}/issues/{ISSUE}/comments?per_page=100")
            comments = sorted(comments, key=lambda x: int(x.get("id", 0)))
            for item in comments:
                cid = int(item.get("id", 0))
                if cid <= int(state["last_comment_id"]): continue
                state["last_comment_id"] = cid
                author = (item.get("user") or {}).get("login", "")
                command = parse_command(item.get("body", ""))
                if author == OWNER and command:
                    request_id = command["id"][:100]
                    if request_id not in state["processed"]:
                        try: result = execute(repo, command)
                        except Exception as exc:
                            result = {"error": type(exc).__name__, "message": str(exc)[:1000]}
                        post_result(token, request_id, result)
                        state["processed"].append(request_id)
                        state["processed"] = state["processed"][-500:]
                        print(f"COMMAND_COMPLETED={request_id} OP={command.get('op')}")
                save_state(state)
            if once:
                print("BRIDGE_ONCE=COMPLETE"); return
            time.sleep(POLL_SECONDS)
        except KeyboardInterrupt:
            print("\nBRIDGE=STOPPED_BY_USER"); return
        except Exception as exc:
            print(f"BRIDGE_RETRY={type(exc).__name__}: {exc}", file=sys.stderr)
            if once: raise
            time.sleep(POLL_SECONDS)

def main():
    parser = argparse.ArgumentParser(description="Restricted BEHZAD_AI GitHub-to-Termux bridge")
    parser.add_argument("--project", default=".", help="Path inside the BEHZAD_AI Git worktree")
    parser.add_argument("--once", action="store_true", help="Poll once and exit")
    args = parser.parse_args()
    repo = find_repo(Path(args.project))
    run(repo, args.once)

if __name__ == "__main__": main()
