#!/usr/bin/env python3
"""Read-only Stage 08 source profiler for the central BEHZAD_AI SQLite database."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.core.config import load_settings
from src.ai_ecosystem.source_readiness import Stage08SourceReadinessProfiler


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Profile real Stage 08 source coverage without modifying SQLite."
    )
    parser.add_argument("--database", help="Central SQLite path; defaults to project settings.")
    parser.add_argument("--sample-limit", type=int, default=1000)
    parser.add_argument("--numeric-coverage-threshold", type=float, default=0.80)
    parser.add_argument("--output", help="Optional JSON report path.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = load_settings()
        database_path = Path(args.database).expanduser().resolve() if args.database else settings.database_path
        profiler = Stage08SourceReadinessProfiler(
            str(database_path),
            sample_limit=args.sample_limit,
            numeric_coverage_threshold=args.numeric_coverage_threshold,
        )
        report = profiler.profile()
        rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
        if args.output:
            output_path = Path(args.output).expanduser().resolve()
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered + "\\n", encoding="utf-8")
            report["report_path"] = str(output_path)
            rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
        print(rendered)
        if report.get("status") in {"DATABASE_MISSING", "DATABASE_UNHEALTHY", "MARKET_DATA_TABLES_MISSING"}:
            return 2
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({
            "status": "PREFLIGHT_FAILED",
            "error": f"{type(exc).__name__}: {exc}",
        }, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
