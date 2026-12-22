from pathlib import Path

def test_package_contains_audit_script():
    root=Path(__file__).parents[1]
    assert (root/"stage02_registry_forensics_code114.py").is_file()

def test_installer_exists():
    assert (Path(__file__).parents[1]/"INSTALL_CODE116.py").is_file()
