from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts" / "termux_bridge" / "behzad_bridge.py"
SPEC = importlib.util.spec_from_file_location("behzad_bridge_audit_test", SOURCE)
BRIDGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BRIDGE)


def test_task_audit_counts_ascii_numbered_240_items_only():
    task_lines = [f"{i}. Task {i}" for i in range(1, 241)]
    persian_digits = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
    rule_lines = [
        f"{str(i).translate(persian_digits)}. قانون اجرایی {i}"
        for i in range(1, 12)
    ]
    content = "\n".join(task_lines + ["", "## ۱۹. قوانین اجرا"] + rule_lines)

    ids = BRIDGE.extract_task_ids(content)

    assert len(ids) == 240
    assert len(set(ids)) == 240
    assert ids == list(range(1, 241))


def test_task_audit_detects_missing_ascii_task_id():
    task_lines = [f"{i}. Task {i}" for i in range(1, 241) if i != 17]
    content = "\n".join(task_lines)

    ids = BRIDGE.extract_task_ids(content)

    assert len(ids) == 239
    assert 17 not in ids


def test_task_audit_detects_duplicate_ascii_task_id():
    task_lines = [f"{i}. Task {i}" for i in range(1, 241)]
    task_lines.append("17. Duplicate")
    ids = BRIDGE.extract_task_ids("\n".join(task_lines))

    assert len(ids) == 241
    assert ids.count(17) == 2
