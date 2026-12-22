#!/usr/bin/env python3
"""Run the read-only Stage 08 source readiness profiler."""
from __future__ import annotations
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ai_ecosystem.source_readiness import Stage08SourceReadinessProfiler


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", default=str(ROOT))
    parser.add_argument("--database", default=None)
    parser.add_argument("--sample-limit", type=int, default=1000)
    args = parser.parse_args()
    project_root = Path(args.project_root).resolve()
    database = Path(args.database).resolve() if args.database else project_root / "database" / "behzad_ai.sqlite3"
    report = Stage08SourceReadinessProfiler(str(database), sample_limit=args.sample_limit).profile()
    report["project_root"] = str(project_root)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] in {"AWAITING_SOURCE", "SOURCE_PRESENT_MAPPING_REVIEW_REQUIRED"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
