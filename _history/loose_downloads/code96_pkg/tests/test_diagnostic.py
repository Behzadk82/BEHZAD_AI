import importlib.util
from pathlib import Path
p=Path(__file__).parents[1]/'stage01_network_recovery_diagnostic.py'
s=importlib.util.spec_from_file_location('d',p); d=importlib.util.module_from_spec(s); s.loader.exec_module(d)
def test_doh_query_shape(monkeypatch):
    class R:
        status=200
        def read(self,n): return b'{"Status":0,"Answer":[{"type":1,"data":"1.2.3.4"}]}'
    class C:
        def __init__(self,*a,**k): pass
        def request(self,*a,**k): pass
        def getresponse(self): return R()
        def close(self): pass
    monkeypatch.setattr(d,'PinnedHTTPSConnection',C)
    x=d.doh_query('example.com','1.1.1.1','cloudflare-dns.com')
    assert x['ok'] and x['ips']==['1.2.3.4']
def test_invalid_doh_response(monkeypatch):
    class R:
        status=200
        def read(self,n): return b'{"Status":3}'
    class C:
        def __init__(self,*a,**k): pass
        def request(self,*a,**k): pass
        def getresponse(self): return R()
        def close(self): pass
    monkeypatch.setattr(d,'PinnedHTTPSConnection',C)
    assert not d.doh_query('bad.invalid','1.1.1.1','cloudflare-dns.com')['ok']
def test_project_diagnostic_is_read_only():
    src=p.read_text(); assert "'database_modified':False" in src and 'no migration' in (Path(__file__).parents[1]/'README.txt').read_text()
def test_only_allowlisted_rss_categories():
    src=p.read_text(); assert "'company_news','industry_news','economic_news','global_news'" in src
