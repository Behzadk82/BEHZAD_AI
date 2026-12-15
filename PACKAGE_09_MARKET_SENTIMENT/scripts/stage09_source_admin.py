#!/usr/bin/env python3
"""Operator CLI for registering and validating Stage 09 data sources.

This CLI never certifies legal rights. A human operator must review the
publisher/platform terms and explicitly attest to that review before a check.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.config import load_settings
from src.core.database import Database
from src.market_sentiment.quality import source_coverage_snapshot
from src.market_sentiment.service import MarketSentimentService
from src.market_sentiment.source_governance import source_readiness_report
from src.market_sentiment.source_runtime import SourceRuntime


def _json(value):
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def _service(root: Path) -> MarketSentimentService:
    settings = load_settings(root)
    service = MarketSentimentService(Database(settings.database_path, settings.busy_timeout_ms))
    service.settings = settings
    service.initialize()
    return service


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='BEHZAD_AI Stage 09 source administration')
    parser.add_argument('--root', type=Path, default=ROOT, help='BEHZAD_AI project root')
    sub = parser.add_subparsers(dest='command', required=True)

    reg = sub.add_parser('register', help='register a source; does not approve its rights')
    reg.add_argument('--name', required=True)
    reg.add_argument('--type', required=True, choices=['news', 'social', 'survey', 'fund_flow', 'positioning', 'earnings_call'])
    reg.add_argument('--url')
    reg.add_argument('--owner')
    reg.add_argument('--primary-source', action='store_true')
    reg.add_argument('--ownership-verified', action='store_true')
    reg.add_argument('--historical-accuracy', type=float)
    reg.add_argument('--transparency', type=float)
    reg.add_argument('--correction-policy', action='store_true')
    reg.add_argument('--limitation', action='append', default=[])

    rights = sub.add_parser('rights', help='record a human-reviewed rights/access decision')
    rights.add_argument('--source-id', required=True)
    rights.add_argument('--terms-url', required=True)
    rights.add_argument('--access-basis', required=True)
    rights.add_argument('--retention-policy', required=True)
    rights.add_argument('--credential-env')
    rights.add_argument('--reviewed-at')

    check = sub.add_parser('check', help='run one bounded check after rights review')
    check.add_argument('--source-id', required=True)
    check.add_argument('--confirm-terms-reviewed', action='store_true', required=True,
                       help='operator attests that current terms and reuse rights were reviewed')
    check.add_argument('--platform', choices=['x', 'reddit', 'telegram'])
    check.add_argument('--confirm-platform-rights', action='store_true')
    check.add_argument('--consent-from-each-user', action='store_true')
    check.add_argument('--consent-scope-matches', action='store_true')

    sub.add_parser('summary', help='show source checks and status')
    sub.add_parser('coverage', help='show source rights/check freshness and stored coverage')
    sub.add_parser('candidates', help='show candidate sources; candidates are not pre-approved')
    hist = sub.add_parser('history', help='show bounded source check history')
    hist.add_argument('--source-id', required=True)
    hist.add_argument('--limit', type=int, default=20)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    root = args.root.resolve()
    if not (root / 'src' / 'core' / 'database.py').is_file():
        raise SystemExit(f'Not a BEHZAD_AI project root: {root}')
    service = _service(root)

    if args.command == 'register':
        source_id = service.register_source(
            name=args.name, source_type=args.type, url=args.url, owner=args.owner,
            primary_source=args.primary_source, ownership_verified=args.ownership_verified,
            historical_accuracy=args.historical_accuracy, transparency=args.transparency,
            correction_policy=args.correction_policy, limitations=args.limitation,
        )
        _json({'source_id': source_id, 'registered': True,
               'rights_status': 'AWAITING_HUMAN_REVIEW',
               'next_step': 'Review publisher/platform terms, then run the rights command.'})
    elif args.command == 'rights':
        _json(service.update_source_rights(
            source_id=args.source_id, terms_url=args.terms_url, access_basis=args.access_basis,
            retention_policy=args.retention_policy, credential_env=args.credential_env,
            reviewed_at=args.reviewed_at,
        ))
    elif args.command == 'check':
        result = SourceRuntime(service).check(
            args.source_id, terms_verified=args.confirm_terms_reviewed,
            platform=args.platform, rights_confirmed=args.confirm_platform_rights,
            consent_from_each_user=args.consent_from_each_user,
            consent_scope_matches=args.consent_scope_matches,
        )
        _json(result)
        return 0 if result['status'] == 'OK' else 2
    elif args.command == 'summary':
        _json(SourceRuntime(service).summary())
    elif args.command == 'coverage':
        _json(source_coverage_snapshot(service.db))
    elif args.command == 'candidates':
        _json(source_readiness_report())
    elif args.command == 'history':
        _json(SourceRuntime(service).history(args.source_id, args.limit))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
