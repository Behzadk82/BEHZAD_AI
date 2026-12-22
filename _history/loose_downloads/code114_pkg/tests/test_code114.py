from pathlib import Path
def test_script_exists():
    assert (Path(__file__).parents[1]/"stage02_registry_forensics_code114.py").is_file()
