"""Regression tests for the restricted Termux bridge task-list audit."""

import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
BRIDGE_PATH = ROOT / "scripts" / "termux_bridge" / "behzad_bridge.py"
SPEC = importlib.util.spec_from_file_location("behzad_bridge_under_test", BRIDGE_PATH)
BRIDGE = importlib.util.module_from_spec(SPEC)
assert SPEC is not None and SPEC.loader is not None
SPEC.loader.exec_module(BRIDGE)


class TaskListAuditTests(unittest.TestCase):
    def test_readonly_database_audit_rejects_user_supplied_arguments(self):
        command = {"id": "test", "op": "stage01_db_readonly_audit", "database_path": "/tmp/other.db"}
        with self.assertRaises(RuntimeError):
            BRIDGE.stage01_db_readonly_audit(ROOT, command)

    def test_section_19_rules_are_not_counted_as_main_tasks(self):
        result = BRIDGE.audit_task_list(ROOT)

        self.assertEqual(result["numbered_items"], 240)
        self.assertEqual(result["unique_ids"], 240)
        self.assertTrue(result["ids_1_to_240_complete"])
        self.assertTrue(result["expected_sha256_match"])
        self.assertEqual(result["canonical_promotion"], "NOT_PERFORMED")
        self.assertEqual(result["control_file_overwrite"], "NOT_PERFORMED")


if __name__ == "__main__":
    unittest.main()
