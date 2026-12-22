from pathlib import Path

def test_code112_audit_script_is_present():
    p = Path(__file__).resolve().parents[1] / "stage02_rolling_std_source_audit_code112.py"
    assert p.is_file()
    assert "ROLLING_STD" in p.read_text(encoding="utf-8")
