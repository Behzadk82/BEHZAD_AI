from __future__ import annotations

import contextlib
import io
import json
import unittest
from unittest.mock import patch

from src.data.cli import main


class FakeService:
    def __init__(self):
        pass

    def database_quality_snapshot(self):
        return {
            "read_only": True,
            "acceptance": "PASS_PHYSICAL_INTEGRITY_ONLY",
            "market_history": {"records": 17},
        }


class DataCliTests(unittest.TestCase):
    def test_quality_snapshot_command_emits_read_only_report(self):
        output = io.StringIO()
        with patch("src.data.cli.DataService", FakeService):
            with contextlib.redirect_stdout(output):
                result = main(["quality-snapshot"])
        self.assertEqual(result, 0)
        payload = json.loads(output.getvalue())
        self.assertTrue(payload["read_only"])
        self.assertEqual(payload["market_history"]["records"], 17)
        self.assertEqual(payload["acceptance"], "PASS_PHYSICAL_INTEGRITY_ONLY")


if __name__ == "__main__":
    unittest.main()
