from pathlib import Path

def test_installer_exists():
    assert (Path(__file__).parents[1]/"INSTALL_CODE115.py").is_file()
