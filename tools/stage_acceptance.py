#!/usr/bin/env python3
"""Stage acceptance verifier for BEHZAD_AI.

Reads capability records from PROJECT_CONTROL/CAPABILITY_REGISTRY.json for one
stage and produces evidence-based acceptance output:

  * every declared file must exist,
  * every declared test file is executed with pytest (real result, not a claim),
  * the central SQLite database is inspected read-only and hashed before/after
    to prove the verification did not write to it.

The tool never claims a stage is "completed". Completion also requires CI,
Termux execution on the operational database and real-source acceptance, which
this tool cannot observe. It reports exactly what it measured and marks the
rest as NOT_VERIFIED.

Usage:
    python3 tools/stage_acceptance.py --stage 01
    python3 tools/stage_acceptance.py --stage 01 --no-tests --db database/behzad_ai.sqlite3
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "PROJECT_CONTROL" / "CAPABILITY_REGISTRY.json"
DEFAULT_OUT = ROOT / "PROJECT_CONTROL" / "STAGE_ACCEPTANCE"
DEFAULT_DB = ROOT / "database" / "behzad_ai.sqlite3"

TERMUX_UNVERIFIED = "NOT_RUN_BY_THIS_TOOL"
SOURCE_UNVERIFIED = "AWAITING_SOURCE"
CI_UNVERIFIED = "NOT_VERIFIED_BY_THIS_TOOL"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_stage(value) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    digits = "".join(ch for ch in text if ch.isdigit())
    return digits.lstrip("0") or "0"


def display_path(path: Path) -> str:
    """Render a path relative to the repository when possible."""
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stage_id_prefix(stage: str) -> str:
    """Canonical capability-id prefix for a stage, e.g. ``4`` -> ``STAGE04-``."""
    wanted = normalize_stage(stage)
    return f"STAGE{wanted.zfill(2)}-"


def load_stage_capabilities(stage: str) -> tuple[list[dict], dict, list[dict]]:
    """Select the capabilities that belong to one stage.

    The registry also holds capability records named after delivery batches
    (``BATCH14-*``) whose ``stage`` field carries a batch-phase number that
    collides with the 19-stage numbering. Those records are never mixed into a
    stage acceptance run: a record must both declare the stage and use the
    canonical ``STAGE0N-`` id family. Records excluded for that reason are
    returned separately so the mismatch stays visible instead of disappearing.
    """
    if not REGISTRY.is_file():
        raise SystemExit(f"capability registry not found: {REGISTRY}")
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    wanted = normalize_stage(stage)
    prefix = stage_id_prefix(stage)
    selected: list[dict] = []
    excluded: list[dict] = []
    for capability in registry.get("capabilities", []):
        if normalize_stage(capability.get("stage")) != wanted:
            continue
        capability_id = str(capability.get("id") or "")
        if capability_id.startswith(prefix):
            selected.append(capability)
        else:
            excluded.append(
                {
                    "id": capability_id or "UNKNOWN",
                    "declared_stage": capability.get("stage"),
                    "reason": (
                        f"identifier does not use the {prefix} family, so its stage "
                        "number refers to a different numbering scheme"
                    ),
                }
            )
    return selected, registry, excluded


def run_pytest(test_files: list[str]) -> dict:
    """Run the declared test files and return a real, attributable result."""
    command = [sys.executable, "-m", "pytest", "-q", *test_files]
    try:
        completed = subprocess.run(
            command,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=1800,
        )
    except subprocess.TimeoutExpired:
        return {
            "command": " ".join(command),
            "result": "TIMEOUT",
            "returncode": None,
            "summary": "pytest timed out after 1800s",
        }

    output = (completed.stdout or "") + (completed.stderr or "")
    lines = [line.strip() for line in output.strip().splitlines() if line.strip()]
    summary = lines[-1] if lines else ""
    return {
        "command": " ".join(command),
        "result": "PASS" if completed.returncode == 0 else "FAIL",
        "returncode": completed.returncode,
        "summary": summary[:500],
    }


def inspect_database(db_path: Path) -> dict:
    """Open the central database strictly read-only and report its health."""
    before = sha256_file(db_path)
    report = {
        "path": display_path(db_path),
        "exists": db_path.is_file(),
        "sqlite_mode": "read-only (mode=ro)",
        "hash_before": before,
        "hash_after": None,
        "hash_unchanged": None,
        "integrity_check": None,
        "foreign_key_violations": None,
        "table_count": None,
        "writes_performed": False,
    }
    if not db_path.is_file():
        report["error"] = "database file not found"
        return report

    uri = f"file:{db_path.as_posix()}?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True)
        try:
            report["integrity_check"] = connection.execute("PRAGMA integrity_check").fetchone()[0]
            report["foreign_key_violations"] = len(
                connection.execute("PRAGMA foreign_key_check").fetchall()
            )
            report["table_count"] = connection.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table'"
            ).fetchone()[0]
        finally:
            connection.close()
    except sqlite3.Error as exc:  # pragma: no cover - defensive
        report["error"] = f"{type(exc).__name__}: {exc}"

    after = sha256_file(db_path)
    report["hash_after"] = after
    report["hash_unchanged"] = before == after
    return report


def evaluate_capability(capability: dict, run_tests: bool) -> dict:
    capability_id = capability.get("id") or "UNKNOWN"
    files = list(capability.get("files") or [])
    missing = [name for name in files if not (ROOT / name).exists()]
    test_files = [name for name in files if name.startswith("tests/") and (ROOT / name).is_file()]

    record = {
        "id": capability_id,
        "name": capability.get("name"),
        "registry_status": capability.get("status"),
        "declared_files": files,
        "missing_files": missing,
        "test_files": test_files,
        "code_present": not missing,
        "unit_test": {"result": "NOT_RUN"},
        "ci": CI_UNVERIFIED,
        "termux": TERMUX_UNVERIFIED,
        "real_source": SOURCE_UNVERIFIED,
    }

    if not test_files:
        record["unit_test"] = {
            "result": "NO_TEST_EVIDENCE",
            "summary": "no test file declared for this capability",
        }
    elif run_tests:
        record["unit_test"] = run_pytest(test_files)

    unit_result = record["unit_test"]["result"]
    if not record["code_present"]:
        verdict = "MISSING_CODE"
    elif unit_result == "PASS":
        verdict = "UNIT_VERIFIED"
    elif unit_result in {"NO_TEST_EVIDENCE"}:
        verdict = "CODE_ONLY_NO_TEST_EVIDENCE"
    elif unit_result == "NOT_RUN":
        verdict = "CODE_ONLY_TESTS_NOT_RUN"
    else:
        verdict = "UNIT_TEST_FAILED"
    record["verdict"] = verdict
    return record


def summarize(records: list[dict], db_report: dict | None) -> dict:
    counts: dict[str, int] = {}
    for record in records:
        counts[record["verdict"]] = counts.get(record["verdict"], 0) + 1

    blocking = [
        record["id"]
        for record in records
        if record["verdict"] not in {"UNIT_VERIFIED"}
    ]
    if not records:
        stage_verdict = "NO_CAPABILITIES_REGISTERED"
    elif not blocking:
        stage_verdict = "ALL_REGISTERED_CAPABILITIES_UNIT_VERIFIED"
    else:
        stage_verdict = "PARTIAL"

    return {
        "capability_count": len(records),
        "verdict_counts": counts,
        "capabilities_without_unit_evidence": blocking,
        "stage_verdict": stage_verdict,
        "stage_completion_claimed": False,
        "open_gates": [
            "CI on the pushed branch has not been observed by this tool",
            "Termux execution against the operational SQLite is not performed here",
            "real-source acceptance is not performed here",
        ],
        "database": db_report,
    }


def render_markdown(report: dict) -> str:
    stage = report["stage"]
    summary = report["summary"]
    lines = [
        f"# گزارش پذیرش مرحله {stage} — {report['generated_at_utc']}",
        "",
        "این گزارش به‌صورت خودکار توسط `tools/stage_acceptance.py` تولید شده است و فقط چیزهایی را ثبت می‌کند که واقعاً اندازه‌گیری شده‌اند.",
        "",
        "## خلاصه",
        "",
        f"- تعداد قابلیت‌های ثبت‌شده در رجیستری برای این مرحله: {summary['capability_count']}",
        f"- نتیجه مرحله: `{summary['stage_verdict']}`",
        "- تکمیل مرحله در این گزارش اعلام نمی‌شود؛ این گزارش فقط کد و آزمون واحد را می‌سنجد.",
        "",
        "قابلیت‌های بدون شاهد آزمون واحد: "
        + ("هیچ‌کدام." if not summary["capabilities_without_unit_evidence"] else "، ".join(summary["capabilities_without_unit_evidence"])),
        "",
        "| شمارش | تعداد |",
        "|---|---:|",
    ]
    for verdict, count in sorted(summary["verdict_counts"].items()):
        lines.append(f"| {verdict} | {count} |")

    lines += [
        "",
        "## قابلیت‌ها",
        "",
        "| شناسه | کد موجود | آزمون واحد | نتیجه |",
        "|---|---|---|---|",
    ]
    for record in report["capabilities"]:
        unit = record["unit_test"]
        unit_text = unit.get("result", "NOT_RUN")
        if unit.get("summary"):
            unit_text = f"{unit_text} ({unit['summary']})"
        lines.append(
            f"| {record['id']} | {'yes' if record['code_present'] else 'NO'} | "
            f"{unit_text} | `{record['verdict']}` |"
        )

    db = summary.get("database")
    if db and not db.get("exists"):
        lines += [
            "",
            "## پایگاه داده",
            "",
            f"- مسیر مورد انتظار: `{db['path']}`",
            "- این فایل در محیط فعلی موجود نیست، بنابراین بازرسی پایگاه داده انجام نشد.",
            "- پایگاه عملیاتی روی گوشی نگهداری می‌شود و در مخزن قرار نمی‌گیرد؛ پذیرش آن نیازمند اجرای Termux است.",
        ]
    elif db:
        lines += [
            "",
            "## پایگاه داده (فقط خواندنی)",
            "",
            f"- مسیر: `{db['path']}`",
            f"- حالت بازکردن: {db['sqlite_mode']}",
            f"- integrity_check: `{db['integrity_check']}`",
            f"- نقض کلید خارجی: {db['foreign_key_violations']}",
            f"- تعداد جدول: {db['table_count']}",
            f"- هش قبل/بعد یکسان: `{db['hash_unchanged']}` — نوشتن انجام نشد: `{not db['writes_performed']}`",
        ]

    excluded = report.get("excluded_capabilities") or []
    if excluded:
        lines += [
            "",
            "## رکوردهای خارج‌شده از این مرحله",
            "",
            "این رکوردها شماره مرحله‌ای دارند که با شماره‌گذاری ۱۹ مرحله‌ای پروژه یکی نیست "
            "(خانواده شناسه آن‌ها `BATCH` است). آن‌ها در این گزارش ارزیابی نشده‌اند تا شاهد "
            "مرحله با قابلیت‌های نامرتبط مخلوط نشود؛ خودِ رکوردها دست‌نخورده در رجیستری باقی مانده‌اند.",
            "",
            "| شناسه | مرحله ثبت‌شده | دلیل |",
            "|---|---|---|",
        ]
        for item in excluded:
            lines.append(f"| {item['id']} | {item['declared_stage']} | {item['reason']} |")

    lines += [
        "",
        "## دروازه‌های باز که این ابزار نمی‌تواند ببندد",
        "",
    ]
    lines += [f"- {gate}" for gate in summary["open_gates"]]
    lines += [
        "",
        "عبور آزمون واحد به‌تنهایی به معنای تکمیل مرحله نیست؛ پذیرش منبع واقعی و اجرای Termux جداگانه لازم است.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify stage acceptance evidence")
    parser.add_argument("--stage", required=True, help="stage identifier such as 01")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="central SQLite path (read-only)")
    parser.add_argument("--no-tests", action="store_true", help="skip pytest execution")
    parser.add_argument("--no-db", action="store_true", help="skip database inspection")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT))
    args = parser.parse_args(argv)

    capabilities, registry, excluded = load_stage_capabilities(args.stage)
    records = [evaluate_capability(cap, run_tests=not args.no_tests) for cap in capabilities]
    db_report = None if args.no_db else inspect_database(Path(args.db))

    generated_at = utc_now()
    report = {
        "schema_version": 1,
        "tool": "tools/stage_acceptance.py",
        "project": registry.get("project", "BEHZAD_AI"),
        "stage": normalize_stage(args.stage),
        "generated_at_utc": generated_at,
        "registry_path": str(REGISTRY.relative_to(ROOT)),
        "tests_executed": not args.no_tests,
        "capabilities": records,
        "excluded_capabilities": excluded,
        "summary": summarize(records, db_report),
    }

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = generated_at.replace(":", "").replace("-", "").split(".")[0] + "Z"
    stem = f"STAGE{normalize_stage(args.stage).zfill(2)}_ACCEPTANCE_{stamp}"
    json_path = out_dir / f"{stem}.json"
    md_path = out_dir / f"{stem}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")

    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    print(f"\nwrote {display_path(json_path)}")
    print(f"wrote {display_path(md_path)}")
    return 0 if report["summary"]["stage_verdict"] != "PARTIAL" else 1


if __name__ == "__main__":
    raise SystemExit(main())
