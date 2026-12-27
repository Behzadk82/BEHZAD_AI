"""Regression tests for the restricted Termux bridge task-list audit."""

import importlib.util
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
BRIDGE_PATH = ROOT / "scripts" / "termux_bridge" / "behzad_bridge.py"
SPEC = importlib.util.spec_from_file_location("behzad_bridge_under_test", BRIDGE_PATH)
BRIDGE = importlib.util.module_from_spec(SPEC)
assert SPEC is not None and SPEC.loader is not None
SPEC.loader.exec_module(BRIDGE)


class TaskListAuditTests(unittest.TestCase):
    def test_supplemental_ledger_preserves_all_240_task_ids_and_titles(self):
        ledger_path = ROOT / "PROJECT_CONTROL" / "TASK_EXECUTION_LEDGER_240.json"
        crosswalk_path = ROOT / "PROJECT_CONTROL" / "240_TASK_CAPABILITY_EVIDENCE_CROSSWALK_20261227.json"
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        crosswalk = json.loads(crosswalk_path.read_text(encoding="utf-8"))

        ledger_tasks = ledger["tasks"]
        source_tasks = crosswalk["tasks"]
        self.assertEqual(len(ledger_tasks), 240)
        self.assertEqual([x["task_number"] for x in ledger_tasks], list(range(1, 241)))
        self.assertEqual(
            [(x["task_number"], x["task_title"]) for x in ledger_tasks],
            [(x["task_number"], x["task_title"]) for x in source_tasks],
        )
        self.assertEqual(ledger["invariants"]["source_file_modified"], False)
        self.assertEqual(ledger["summary"]["in_progress_tasks"], 1)
        self.assertEqual(ledger["summary"]["partial_tasks"], 9)
        self.assertEqual(ledger["summary"]["not_assessed_tasks"], 230)
        self.assertEqual(ledger["summary"]["verified_tasks"], 0)
        self.assertEqual(ledger_tasks[0]["status"], "IN_PROGRESS")
        self.assertTrue(all(x["status"] == "PARTIAL" for x in ledger_tasks[1:10]))
        self.assertTrue(all(x["status"] == "NOT_ASSESSED" for x in ledger_tasks[10:]))

    def test_supplemental_ledger_matches_protected_source(self):
        source_path = ROOT / "PROJECT_CONTROL" / "RECOVERY_CANDIDATES" / "MASTER_TASK_LIST_240_CANDIDATE.md"
        ledger_path = ROOT / "PROJECT_CONTROL" / "TASK_EXECUTION_LEDGER_240.json"
        source_text = source_path.read_text(encoding="utf-8-sig")
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))

        task_section = source_text.split("## ۱۹. قوانین اجرای پروژه", 1)[0]
        source_tasks = [
            (int(match.group(1)), match.group(2).strip())
            for match in re.finditer(r"(?m)^([0-9]{1,3})[.)]\s+(.+?)\s*$", task_section)
        ]
        ledger_tasks = [(item["task_number"], item["task_title"]) for item in ledger["tasks"]]

        self.assertEqual(len(source_tasks), 240)
        self.assertEqual([number for number, _ in source_tasks], list(range(1, 241)))
        self.assertEqual(ledger_tasks, source_tasks)
        self.assertEqual(ledger["source"]["sha256"], "7408e4456f5c0ee2679a4d28695962e495aa5f3820b5591f46411e3e7e91ef9c")
        self.assertTrue(BRIDGE.audit_task_list(ROOT)["expected_sha256_match"])
        task_01 = ledger["tasks"][0]
        self.assertEqual(task_01["task_title"], "مدیریت وظایف")
        self.assertEqual(task_01["status"], "IN_PROGRESS")
        self.assertGreaterEqual(len(task_01["acceptance_criteria"]), 5)
        self.assertTrue(task_01["evidence_refs"])

    def test_all_240_task_records_have_control_fields(self):
        ledger_path = ROOT / "PROJECT_CONTROL" / "TASK_EXECUTION_LEDGER_240.json"
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        allowed_statuses = {"NOT_ASSESSED", "IN_PROGRESS", "PARTIAL", "AWAITING_SOURCE", "VERIFIED"}
        required_fields = {
            "task_number", "task_title", "section", "status", "owner",
            "dependencies", "acceptance_criteria", "evidence_refs",
            "blockers", "last_reviewed_utc", "owner_assignment_status",
            "acceptance_criteria_status", "evidence_status",
        }

        self.assertEqual(len(ledger["tasks"]), 240)
        for task in ledger["tasks"]:
            self.assertTrue(required_fields.issubset(task))
            self.assertIn(task["status"], allowed_statuses)
            self.assertIsInstance(task["dependencies"], list)
            self.assertIsInstance(task["acceptance_criteria"], list)
            self.assertIsInstance(task["evidence_refs"], list)
            self.assertIsInstance(task["blockers"], list)
            self.assertIn(task["owner_assignment_status"], {"ASSIGNED", "UNASSIGNED_PENDING_PROJECT_OWNER_ASSIGNMENT"})
            self.assertEqual(task["acceptance_criteria_status"], "DEFINED" if task["acceptance_criteria"] else "NOT_DEFINED")
            self.assertEqual(task["evidence_status"], "LINKED" if task["evidence_refs"] else "NOT_LINKED")
            if task["status"] == "VERIFIED":
                self.assertTrue(task["acceptance_criteria"])
                self.assertTrue(task["evidence_refs"])

    def test_issue_comment_reader_fetches_all_pages(self):
        first_page = [{"id": 8113000000 + i} for i in range(100)]
        second_page = [{"id": 8113000100}, {"id": 8113000101}]
        with patch.object(BRIDGE, "api", side_effect=[first_page, second_page]) as mocked_api:
            comments = BRIDGE.fetch_issue_comments("test-token")

        self.assertEqual(len(comments), 102)
        self.assertEqual(comments[0]["id"], 8113000000)
        self.assertEqual(comments[-1]["id"], 8113000101)
        self.assertEqual(mocked_api.call_count, 2)
        self.assertIn("per_page=100&page=1", mocked_api.call_args_list[0].args[1])
        self.assertIn("per_page=100&page=2", mocked_api.call_args_list[1].args[1])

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
