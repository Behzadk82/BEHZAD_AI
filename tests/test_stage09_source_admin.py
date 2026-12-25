import json
from pathlib import Path

from src.market_sentiment import source_runtime
from src.market_sentiment.quality import assess_observation
from scripts.stage09_source_admin import main


def test_positioning_coverage_must_be_probability_like_fraction():
    payload = {
        'instrument_id': 'IR-01', 'observed_at': '2026-12-14T00:00:00+03:30',
        'positions': {'long': 10}, 'methodology': 'official weekly report',
        'participant_definition': 'reporting participants', 'coverage': 1.2,
    }
    result = assess_observation('positioning', payload)
    assert result['accepted'] is False
    assert 'coverage must be between 0 and 1' in result['errors']
    assert assess_observation('positioning', {**payload, 'coverage': 0.85})['accepted']


def test_cli_register_rights_and_blocked_check_without_network(tmp_path, monkeypatch, capsys):
    root = next(parent for parent in Path(__file__).resolve().parents
                 if (parent / 'src' / 'core' / 'database.py').is_file())
    db_path = tmp_path / 'stage09_cli.sqlite3'
    monkeypatch.setenv('BEHZAD_AI_DB_PATH', str(db_path))

    assert main(['--root', str(root), 'register', '--name', 'publisher-feed',
                 '--type', 'news', '--url', 'https://example.test/rss']) == 0
    registered = json.loads(capsys.readouterr().out)
    source_id = registered['source_id']
    assert registered['rights_status'] == 'AWAITING_HUMAN_REVIEW'

    def no_network(*args, **kwargs):
        raise AssertionError('check should be blocked before network while rights metadata is absent')
    monkeypatch.setattr(source_runtime, '_fetch', no_network)
    assert main(['--root', str(root), 'check', '--source-id', source_id,
                 '--confirm-terms-reviewed']) == 2
    check = json.loads(capsys.readouterr().out)
    assert check['status'] == 'BLOCKED'
    assert check['error_code'] == 'RIGHTS_METADATA_NOT_RECORDED'

    assert main(['--root', str(root), 'rights', '--source-id', source_id,
                 '--terms-url', 'https://example.test/terms',
                 '--access-basis', 'Publisher terms and permitted RSS reuse reviewed by operator.',
                 '--retention-policy', 'Retain raw content for 30 days; derived metrics long term.']) == 0
    rights = json.loads(capsys.readouterr().out)
    assert rights['legal_acceptance'] == 'REQUIRES_HUMAN_REVIEW'
