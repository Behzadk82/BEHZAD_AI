import importlib.util
from pathlib import Path
p=Path(__file__).parents[1]/'stage02_reconciliation_audit_code106.py'
s=importlib.util.spec_from_file_location('code106',p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
def test_norm_persian_and_english():
    assert m.norm('Vortex Indicator') == 'vortex_indicator'
    assert m.norm('تغییرات شناوری') == 'تغییرات_شناوری'
def test_norm_punctuation():
    assert m.norm('A—B / C') == 'a_b_c'
