from pathlib import Path

def test_code113_script_exists():
    p = Path(__file__).resolve().parents[1] / "stage02_rolling_std_registry_wiring_code113.py"
    assert p.is_file()
    assert "FUNCTIONS" in p.read_text(encoding="utf-8")
