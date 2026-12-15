#!/usr/bin/env python3
"""Inspect real market-observation coverage for Stage 08; never trains or fabricates data."""
import json
from src.ai_ecosystem.project_integration import Stage08ProjectIntegration, Stage08IntegrationError


def main():
    integration = Stage08ProjectIntegration()
    try:
        result = integration.source_inventory()
    except Exception as exc:
        print(json.dumps({'status':'FAIL','error':f'{type(exc).__name__}: {exc}'},ensure_ascii=False,indent=2))
        return 1
    result['status'] = 'SOURCE_DATA_PRESENT_MAPPING_REQUIRED' if result['observation_count'] else 'AWAITING_SOURCE'
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
